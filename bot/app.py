"""Анонимные вопросы: личная ссылка, ответы и картинка для историй."""
from __future__ import annotations

import asyncio
import contextlib
import secrets
from datetime import datetime, timedelta, timezone
from sqlite3 import Row
from urllib.parse import quote as url

from aiogram import F
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import BufferedInputFile, CallbackQuery, ChatMemberUpdated, InlineKeyboardMarkup, Message, User

from bot import draw
from bot.kit import About, Alert, App, Blocked, Tap, keys, reach, show
from bot.words import count, esc, short, upper_first

ABOUT = About(
    description="Принимаю анонимные вопросы.\n\nВы получаете личную ссылку и делитесь ею. Люди пишут, не называя себя, вы отвечаете прямо здесь. Ответ можно забрать картинкой для историй.",
    short="Анонимные вопросы по личной ссылке и ответы картинкой",
    commands={"start": "Моя ссылка", "inbox": "Вопросы без ответа", "settings": "Приветствие, пауза, новая ссылка", "help": "Как это устроено"},
)
STEPS = [
    """
    CREATE TABLE people(
        id INTEGER PRIMARY KEY, name TEXT NOT NULL, code TEXT NOT NULL UNIQUE, hello TEXT, paused INTEGER NOT NULL DEFAULT 0,
        blocked INTEGER NOT NULL DEFAULT 0, banned INTEGER NOT NULL DEFAULT 0, visits INTEGER NOT NULL DEFAULT 0
    );
    -- sender нужен, чтобы доставить ответ и заблокировать обидчика; через 30 дней он стирается
    CREATE TABLE questions(
        id INTEGER PRIMARY KEY AUTOINCREMENT, owner INTEGER NOT NULL REFERENCES people(id), sender INTEGER, text TEXT NOT NULL, at REAL NOT NULL,
        answer TEXT, card INTEGER, state TEXT NOT NULL DEFAULT 'new' CHECK(state IN ('new', 'answered', 'gone'))
    );
    CREATE INDEX questions_of ON questions(owner, state);
    CREATE INDEX questions_from ON questions(sender, at);
    CREATE TABLE blocks(owner INTEGER NOT NULL, sender INTEGER NOT NULL, at REAL NOT NULL, PRIMARY KEY(owner, sender)) WITHOUT ROWID;
    """
]
KEEP = timedelta(days=30)  # сколько хранится связь вопроса с отправителем
MAX_TEXT = 1000
PER_OWNER, PER_DAY = 5, 40  # вопросов одному человеку за 10 минут и всем вместе за сутки
HELLO = "Спросите меня о чём угодно"
HELP = f"""<b>Как это работает</b>
Вы делитесь ссылкой. По ней человек пишет вопрос, а вы получаете его без имени. Ответить можно кнопкой или обычным ответом на сообщение.

<b>Что видно</b>
Вам: только текст вопроса. Спросившему: ваш ответ и имя, указанное в Telegram.

<b>Что хранится</b>
Чтобы доставить ответ, бот {KEEP.days} дней помнит, от кого пришёл вопрос. Потом эта связь стирается. Тот, у кого запущен бот, технически может её увидеть до этого срока.

<b>Если пишут гадости</b>
Под каждым вопросом есть «Заблокировать»: этот человек больше не сможет вам писать, даже если вы не знаете, кто это."""


class Ask(StatesGroup):
    question = State()  # пишет вопрос для data["owner"]
    answer = State()  # отвечает на data["id"]
    hello = State()


def new_code() -> str:
    """Случайный: по ссылке нельзя узнать номер человека и нельзя подобрать чужую."""
    return secrets.token_urlsafe(9).replace("-", "x").replace("_", "y")


def build(app: App) -> None:
    r, db, bot = app.router, app.db, app.bot
    r.message.filter(F.chat.type == "private")
    admin = int(app.env.get("ADMIN_ID") or 0)

    async def person(user: User) -> Row:
        """Человек из базы. Имя обновляется: его видят те, кому он отвечает."""
        name = short(user.first_name, 40) or "Без имени"
        await db.run("INSERT INTO people(id, name, code) VALUES(?, ?, ?) ON CONFLICT(id) DO UPDATE SET name = excluded.name", user.id, name, new_code())
        return await db.one("SELECT * FROM people WHERE id = ?", user.id)

    async def link(me: Row) -> str:
        return f"https://t.me/{(await bot.me()).username}?start={me['code']}"

    async def mine(owner: int, number: str | int) -> Row | None:
        return await db.one("SELECT * FROM questions WHERE id = ? AND owner = ? AND state != 'gone'", int(number), owner)

    # --- своя страница
    async def home(event: Message | CallbackQuery, me: Row) -> None:
        address = await link(me)
        share = f"https://t.me/share/url?url={url(address)}&text={url(me['hello'] or HELLO)}"
        waiting = await db.value("SELECT count(*) FROM questions WHERE owner = ? AND state = 'new'", me["id"])
        total = await db.value("SELECT count(*) FROM questions WHERE owner = ?", me["id"])
        text = f"Ваша ссылка для анонимных вопросов:\n<code>{address}</code>\n\nПоставьте её в профиль или в историю."
        if me["visits"]:
            text += f"\n\nПереходов: {me['visits']}, вопросов: {total}"
        if me["paused"]:
            text += "\n\n⏸ Сейчас вопросы не принимаются."
        kb = keys(
            [("Поделиться", share, "primary"), ("Скопировать", f"copy:{address}")], [("Картинка для историй", "poster")],
            [(f"Без ответа: {waiting}", "inbox:0")] if waiting else None,
        )
        await show(event, text, kb)

    @r.my_chat_member()
    async def stopped_or_back(event: ChatMemberUpdated) -> None:
        await db.run("UPDATE people SET blocked = ? WHERE id = ?", event.new_chat_member.status == "kicked", event.from_user.id)

    @r.message(CommandStart(deep_link=True))
    async def visit(message: Message, command: CommandObject, state: FSMContext) -> None:
        """Человек пришёл по чьей-то ссылке."""
        me = await person(message.from_user)
        await db.run("UPDATE people SET blocked = 0 WHERE id = ?", me["id"])
        owner = await db.one("SELECT * FROM people WHERE code = ?", command.args)
        await state.clear()
        if not owner:
            await message.answer("Эта ссылка больше не работает: хозяин её сменил.\n\nА это ваша:")
            return await home(message, me)
        if owner["id"] == me["id"]:
            await message.answer("Это ваша собственная ссылка. Отправьте её друзьям.")
            return await home(message, me)
        await db.run("UPDATE people SET visits = visits + 1 WHERE id = ?", owner["id"])
        await invite(message, owner, state)

    async def invite(event: Message | CallbackQuery, owner: Row, state: FSMContext) -> None:
        if owner["paused"] or owner["banned"]:
            await show(event, f"{esc(owner['name'])} сейчас не принимает вопросы.", keys([("Получить свою ссылку", "home")]))
            return
        await state.set_state(Ask.question)
        await state.set_data({"owner": owner["id"]})
        text = f"<b>{esc(owner['name'])}</b>\n«{esc(owner['hello'] or HELLO)}»\n\nНапишите вопрос одним сообщением. Ваше имя не покажут, а ответ придёт сюда."
        await show(event, text, keys([("Отмена", "home")]))

    @r.message(CommandStart())
    async def start(message: Message, state: FSMContext) -> None:
        await state.clear()
        me = await person(message.from_user)
        await db.run("UPDATE people SET blocked = 0 WHERE id = ?", me["id"])
        await home(message, me)

    @r.message(Command("help"))
    async def helps(message: Message) -> None:
        await message.answer(HELP)

    @r.callback_query(Tap("home"))
    async def go_home(call: CallbackQuery, state: FSMContext) -> None:
        await state.clear()
        await home(call, await person(call.from_user))

    @r.callback_query(Tap("poster"))
    async def poster(call: CallbackQuery) -> None:
        me = await person(call.from_user)
        address = (await link(me)).removeprefix("https://")
        picture = await asyncio.to_thread(draw.invitation, me["hello"] or HELLO, me["name"])
        await bot.send_photo(me["id"], BufferedInputFile(picture, "question.png"), caption=f"Выложите картинку в историю и добавьте к ней ссылку:\n<code>{address}</code>")

    # --- вопрос
    async def refusal(sender: int, owner: Row, text: str) -> str | None:
        """Почему вопрос нельзя отправить."""
        now = app.now().timestamp()
        if owner["paused"] or owner["blocked"] or owner["banned"]:
            return f"{esc(owner['name'])} сейчас не принимает вопросы."
        if await db.value("SELECT banned FROM people WHERE id = ?", sender):
            return "Вы больше не можете отправлять вопросы: на вас пожаловались."
        if len(text) < 2:
            return "Слишком коротко. Напишите вопрос словами."
        if len(text) > MAX_TEXT:
            return f"Слишком длинно: {len(text)} знаков, а можно до {MAX_TEXT}. Сократите и отправьте ещё раз."
        if await db.value("SELECT count(*) FROM questions WHERE sender = ? AND owner = ? AND at > ?", sender, owner["id"], now - 600) >= PER_OWNER:
            return "Слишком много вопросов подряд. Подождите десять минут."
        if await db.value("SELECT count(*) FROM questions WHERE sender = ? AND at > ?", sender, now - 86400) >= PER_DAY:
            return "На сегодня вопросов достаточно. Приходите завтра."
        if await db.one("SELECT 1 FROM questions WHERE sender = ? AND owner = ? AND text = ? AND at > ?", sender, owner["id"], text, now - 86400):
            return "Этот вопрос вы уже отправляли."
        return None

    def question_keys(number: int, answered: bool = False) -> InlineKeyboardMarkup:
        if answered:
            return keys([("Картинка с ответом", f"card:{number}", "primary")], [("Изменить ответ", f"reply:{number}")])
        return keys([("Ответить", f"reply:{number}", "primary")], [("Удалить", f"drop:{number}"), ("Заблокировать", f"block:{number}", "danger")])

    @r.message(Ask.question, F.text, ~F.text.startswith("/"))
    async def ask(message: Message, state: FSMContext) -> None:
        me, text = await person(message.from_user), message.text.strip()
        owner = await db.one("SELECT * FROM people WHERE id = ?", (await state.get_data())["owner"])
        if reason := await refusal(me["id"], owner, text):
            await message.answer(reason)
            return
        await state.clear()
        again = keys([("Спросить ещё", f"more:{owner['code']}")], [("Получить свою ссылку", "home")])
        if await db.one("SELECT 1 FROM blocks WHERE owner = ? AND sender = ?", owner["id"], me["id"]):
            await message.answer("Отправил. Ответ придёт сюда.", reply_markup=again)  # заблокированному не сообщаем
            return
        number = await db.add("INSERT INTO questions(owner, sender, text, at) VALUES(?, ?, ?, ?)", owner["id"], me["id"], text, app.now().timestamp())
        try:
            card = await reach(bot.send_message(owner["id"], f"💬 <b>Новый вопрос</b>\n\n{esc(text)}", reply_markup=question_keys(number)))
        except Blocked:
            await db.run("UPDATE people SET blocked = 1 WHERE id = ?", owner["id"])
            await db.run("DELETE FROM questions WHERE id = ?", number)
            await message.answer(f"{esc(owner['name'])} больше не пользуется ботом, вопрос не дошёл.", reply_markup=keys([("Получить свою ссылку", "home")]))
            return
        await db.run("UPDATE questions SET card = ? WHERE id = ?", card.message_id, number)
        await message.answer("Отправил. Ответ придёт сюда.", reply_markup=again)

    @r.message(Ask.question, ~F.text)
    async def only_text(message: Message) -> None:
        await message.answer("Можно только текст. Голос и фото могут вас выдать.")

    @r.callback_query(Tap("more"))
    async def more(call: CallbackQuery, args: list[str], state: FSMContext) -> str | None:
        owner = await db.one("SELECT * FROM people WHERE code = ?", args[0])
        if not owner:
            return "Эта ссылка больше не работает"
        await invite(call, owner, state)

    # --- ответ
    async def deliver_answer(message: Message, question: Row) -> None:
        text = (message.text or "").strip()
        if not text or len(text) > MAX_TEXT:
            await message.answer("Ответ должен быть текстом." if not text else f"Слишком длинно: {len(text)} знаков, а можно до {MAX_TEXT}.")
            return
        first = question["answer"] is None
        await db.run("UPDATE questions SET answer = ?, state = 'answered' WHERE id = ?", text, question["id"])
        me = await person(message.from_user)
        note = "Ответ отправлен." if first else "Новый ответ отправлен."
        if question["sender"] is None:
            note = "Сохранил. Отправить некому: связь с автором вопроса уже стёрта."
        else:
            head = f"<b>{esc(me['name'])}</b> {'отвечает' if first else 'исправляет ответ'} на ваш вопрос:"
            body = f"{head}\n<blockquote>{esc(short(question['text'], 300))}</blockquote>\n{esc(text)}"
            try:
                await reach(bot.send_message(question["sender"], body, reply_markup=keys([("Спросить ещё", f"more:{me['code']}")])))
            except Blocked:
                note = "Сохранил, но автор вопроса остановил бота, ответ до него не дошёл."
        await message.answer(note, reply_markup=question_keys(question["id"], answered=True))
        if question["card"]:
            with contextlib.suppress(TelegramAPIError):
                await bot.edit_message_text(f"✅ <b>Вы ответили</b>\n\n{esc(question['text'])}", chat_id=me["id"], message_id=question["card"], reply_markup=question_keys(question["id"], answered=True))

    @r.callback_query(Tap("reply"))
    async def reply_button(call: CallbackQuery, args: list[str], state: FSMContext) -> str | None:
        question = await mine(call.from_user.id, args[0])
        if not question:
            return "Этого вопроса уже нет"
        await state.set_state(Ask.answer)
        await state.set_data({"id": question["id"]})
        await bot.send_message(call.from_user.id, f"Напишите ответ на вопрос:\n<blockquote>{esc(short(question['text'], 300))}</blockquote>", reply_markup=keys([("Отмена", "stop")]))

    @r.callback_query(Tap("stop"))
    async def stop(call: CallbackQuery, state: FSMContext) -> None:
        await state.clear()
        await show(call, "Хорошо, вопрос подождёт. Все без ответа: /inbox")

    @r.message(F.reply_to_message, F.text, ~F.text.startswith("/"))
    async def swipe_reply(message: Message, state: FSMContext) -> None:
        """Ответ смахиванием на сообщение с вопросом."""
        question = await db.one("SELECT * FROM questions WHERE owner = ? AND card = ? AND state != 'gone'", message.from_user.id, message.reply_to_message.message_id)
        if not question:
            return await plain_text(message, state)
        await state.clear()
        await deliver_answer(message, question)

    @r.message(Ask.answer, ~F.text.startswith("/"))
    async def typed_answer(message: Message, state: FSMContext) -> None:
        question = await mine(message.from_user.id, (await state.get_data())["id"])
        if message.text:
            await state.clear()
        if question:
            await deliver_answer(message, question)
        else:
            await message.answer("Этого вопроса уже нет.")

    @r.callback_query(Tap("card"))
    async def answer_card(call: CallbackQuery, args: list[str]) -> str | None:
        question = await mine(call.from_user.id, args[0])
        if not question or not question["answer"]:
            return "Сначала ответьте на вопрос"
        me = await person(call.from_user)
        picture = await asyncio.to_thread(draw.answer, question["text"], question["answer"], me["name"], f"t.me/{(await bot.me()).username}")
        await bot.send_photo(me["id"], BufferedInputFile(picture, "answer.png"), caption=f"Готово для истории. Ссылка для новых вопросов:\n<code>{(await link(me)).removeprefix('https://')}</code>")
        return None

    # --- защита
    @r.callback_query(Tap("drop"))
    async def drop(call: CallbackQuery, args: list[str]) -> str | None:
        if not await db.run("UPDATE questions SET state = 'gone', text = '' WHERE id = ? AND owner = ? AND state = 'new'", int(args[0]), call.from_user.id):
            return "Уже удалён"
        await show(call, "Вопрос удалён.")

    @r.callback_query(Tap("block"))
    async def block(call: CallbackQuery, args: list[str]) -> Alert | str | None:
        question = await mine(call.from_user.id, args[0])
        if not question:
            return "Уже удалён"
        if question["sender"] is None:
            return Alert("Связь с автором уже стёрта: вопрос старше 30 дней. Его можно только удалить.")
        await db.run("INSERT OR IGNORE INTO blocks VALUES(?, ?, ?)", call.from_user.id, question["sender"], app.now().timestamp())
        await db.run("UPDATE questions SET state = 'gone' WHERE id = ?", question["id"])
        complain = [("Пожаловаться", f"report:{question['id']}")] if admin else []
        await show(call, "Заблокировал. Этот человек больше не сможет вам писать, и он об этом не узнает.", keys([("Разблокировать", f"unblock:{question['id']}"), *complain]))
        return None

    @r.callback_query(Tap("unblock"))
    async def unblock(call: CallbackQuery, args: list[str]) -> None:
        question = await db.one("SELECT sender FROM questions WHERE id = ? AND owner = ?", int(args[0]), call.from_user.id)
        if question:
            await db.run("DELETE FROM blocks WHERE owner = ? AND sender = ?", call.from_user.id, question["sender"])
        await show(call, "Разблокировал.")

    @r.callback_query(Tap("report"))
    async def report(call: CallbackQuery, args: list[str]) -> str:
        question = await db.one("SELECT * FROM questions WHERE id = ? AND owner = ?", int(args[0]), call.from_user.id)
        if not question or not admin or question["sender"] is None:
            return "Пожаловаться уже нельзя"
        text = f"🚩 <b>Жалоба</b>\n\n{esc(question['text'])}"
        with contextlib.suppress(TelegramAPIError):
            await bot.send_message(admin, text, reply_markup=keys([("Запретить писать всем", f"ban:{question['id']}", "danger"), ("Ничего не делать", "ok")]))
        await show(call, "Заблокировал и отправил жалобу. Спасибо.")
        return "Жалоба отправлена"

    @r.callback_query(Tap("ban"), F.from_user.id == admin)
    async def ban(call: CallbackQuery, args: list[str]) -> None:
        sender = await db.value("SELECT sender FROM questions WHERE id = ?", int(args[0]))
        await db.run("UPDATE people SET banned = 1 WHERE id = ?", sender)
        await show(call, "Готово: этот человек больше не сможет никому писать." if sender else "Автор уже неизвестен.")

    @r.callback_query(Tap("ok"), F.from_user.id == admin)
    async def ignore(call: CallbackQuery) -> None:
        await show(call, "Жалоба закрыта.")

    # --- вопросы без ответа
    async def inbox_page(owner: int, page: int) -> tuple[str, InlineKeyboardMarkup]:
        rows = await db.all("SELECT id, text, at FROM questions WHERE owner = ? AND state = 'new' ORDER BY id DESC", owner)
        if not rows:
            return "Вопросов без ответа нет.", keys([("Моя ссылка", "home")])
        size = 6
        pages = (len(rows) - 1) // size + 1
        page = min(max(page, 0), pages - 1)
        shown = rows[page * size : (page + 1) * size]
        turn = ([("‹", f"inbox:{page - 1}")] if page else []) + ([("›", f"inbox:{page + 1}")] if page < pages - 1 else [])
        return f"<b>{upper_first(count(len(rows), 'вопрос ждёт', 'вопроса ждут', 'вопросов ждут'))} ответа</b>", keys(*([(short(x["text"], 50), f"open:{x['id']}")] for x in shown), turn)

    @r.message(Command("inbox"))
    async def inbox(message: Message, state: FSMContext) -> None:
        await state.clear()
        await show(message, *await inbox_page(message.from_user.id, 0))

    @r.callback_query(Tap("inbox"))
    async def inbox_button(call: CallbackQuery, args: list[str]) -> None:
        await show(call, *await inbox_page(call.from_user.id, int(args[0])))

    @r.callback_query(Tap("open"))
    async def open_question(call: CallbackQuery, args: list[str]) -> str | None:
        question = await mine(call.from_user.id, args[0])
        if not question:
            return "Этого вопроса уже нет"
        when = datetime.fromtimestamp(question["at"], timezone.utc)
        text = f'💬 <b>Вопрос</b> <tg-time unix="{int(question["at"])}" format="dt">{when:%d.%m %H:%M} UTC</tg-time>\n\n{esc(question["text"])}'
        sent = await show(call, text, question_keys(question["id"]))
        if sent:
            await db.run("UPDATE questions SET card = ? WHERE id = ?", sent.message_id, question["id"])
        return None

    # --- настройки
    async def settings_page(event: Message | CallbackQuery, me: Row) -> None:
        text = f"<b>Приветствие:</b> «{esc(me['hello'] or HELLO)}»\n<b>Вопросы:</b> {'на паузе' if me['paused'] else 'принимаются'}"
        await show(event, text, keys([("Изменить приветствие", "hello")], [("Принимать вопросы" if me["paused"] else "Поставить на паузу", "pause"), ("Новая ссылка", "relink:ask")]))

    @r.message(Command("settings"))
    async def settings(message: Message, state: FSMContext) -> None:
        await state.clear()
        await settings_page(message, await person(message.from_user))

    @r.callback_query(Tap("settings"))
    async def settings_button(call: CallbackQuery, state: FSMContext) -> None:
        await state.clear()
        await settings_page(call, await person(call.from_user))

    @r.callback_query(Tap("pause"))
    async def pause(call: CallbackQuery) -> None:
        await person(call.from_user)
        await db.run("UPDATE people SET paused = 1 - paused WHERE id = ?", call.from_user.id)
        await settings_page(call, await person(call.from_user))

    @r.callback_query(Tap("relink"))
    async def relink(call: CallbackQuery, args: list[str]) -> None:
        me = await person(call.from_user)
        if args[0] == "ask":
            await show(call, "Сменить ссылку? Старая сразу перестанет работать, её придётся заменить в профиле.", keys([("Сменить", "relink:yes", "danger"), ("Оставить", "settings")]))
            return
        await db.run("UPDATE people SET code = ?, visits = 0 WHERE id = ?", new_code(), me["id"])
        await home(call, await person(call.from_user))

    @r.callback_query(Tap("hello"))
    async def ask_hello(call: CallbackQuery, state: FSMContext) -> None:
        await state.set_state(Ask.hello)
        await show(call, f"Напишите, что увидит гость по вашей ссылке. Сейчас: «{HELLO}» или ваш текст, до 80 знаков.", keys([("Отмена", "settings")]))

    @r.message(Ask.hello, F.text, ~F.text.startswith("/"))
    async def set_hello(message: Message, state: FSMContext) -> None:
        text = " ".join(message.text.split())
        if len(text) > 80:
            await message.answer(f"Слишком длинно: {len(text)} знаков, а можно до 80.")
            return
        await state.clear()
        await person(message.from_user)
        await db.run("UPDATE people SET hello = ? WHERE id = ?", text, message.from_user.id)
        await settings_page(message, await person(message.from_user))

    @r.message(F.text.startswith("/"))
    async def unknown(message: Message) -> None:
        await message.answer("Такой команды нет. Ваша ссылка: /start")

    @r.message()
    async def plain_text(message: Message, state: FSMContext) -> None:
        """Текст без контекста: человек мог забыть нажать «Ответить» или «Спросить ещё»."""
        waiting = await db.value("SELECT count(*) FROM questions WHERE owner = ? AND state = 'new'", message.from_user.id)
        if waiting:
            await message.answer("Чтобы ответить на вопрос, нажмите под ним «Ответить» или смахните сообщение с вопросом влево.", reply_markup=keys([(f"Без ответа: {waiting}", "inbox:0")]))
        else:
            await message.answer("Чтобы задать вопрос, откройте ссылку человека. А это ваша:")
            await home(message, await person(message.from_user))

    async def forget(app: App) -> None:
        """Стирает связь старых вопросов с их авторами."""
        border = (app.now() - KEEP).timestamp()
        await db.run("UPDATE questions SET sender = NULL WHERE at < ? AND sender IS NOT NULL", border)
        await db.run("DELETE FROM questions WHERE state = 'gone' AND at < ?", border)

    app.every(3600, forget)


__all__ = ["ABOUT", "STEPS", "build"]
