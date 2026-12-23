"""Разговоры целиком: хозяин ссылки, гость и то, чего они не должны узнать друг о друге."""
import unittest
from datetime import timedelta

from bot import draw
from tests.fake import BotCase


class Questions(BotCase):
    async def asyncSetUp(self):
        self.env = {"ADMIN_ID": "555"}
        await super().asyncSetUp()
        self.anna, self.oleg = self.person("Аня"), self.person("Олег", "oleg_real")
        await self.anna.says("/start")
        self.code = await self.db.value("SELECT code FROM people WHERE id = ?", self.anna.id)

    async def ask(self, text, who=None):
        who = who or self.oleg
        await who.says(f"/start {self.code}")
        await who.says(text)

    async def test_question_and_answer(self):
        await self.oleg.says(f"/start {self.code}")
        self.assertIn("Аня\n«Спросите меня о чём угодно»\n\nНапишите вопрос", self.oleg.last.text)
        await self.oleg.says("Какая твоя любимая книга?")
        self.assertIn("Отправил", self.oleg.last.text)
        self.assertEqual(str(self.anna.last), "💬 Новый вопрос\n\nКакая твоя любимая книга?\n[Ответить]\n[Удалить] [Заблокировать]")
        await self.anna.taps("Ответить")
        await self.anna.says("Мастер и Маргарита")
        self.assertIn("Ответ отправлен", self.anna.last.text)
        self.assertEqual(self.oleg.last.text, "Аня отвечает на ваш вопрос:\nКакая твоя любимая книга?\nМастер и Маргарита")

    async def test_owner_never_sees_who_asked(self):
        await self.ask("Привет?")
        for word in ("Олег", "oleg", str(self.oleg.id)):
            self.assertNotIn(word, self.anna.screen)
        data = " ".join(b.callback_data or b.url or "" for n in self.anna.notes for b in n.buttons)
        self.assertNotIn(str(self.oleg.id), data, "номер отправителя не должен попасть и в кнопки")
        self.assertNotIn(str(self.anna.id), " ".join(b.callback_data or b.url or "" for n in self.oleg.notes for b in n.buttons))

    async def test_reply_by_swipe_and_change(self):
        await self.ask("Первый вопрос")
        first = self.anna.last
        await self.ask("Второй вопрос")
        await self.anna.says("Ответ на первый", reply=first)
        self.assertIn("Первый вопрос\nОтвет на первый", self.oleg.last.text)
        self.assertIn("✅ Вы ответили\n\nПервый вопрос", first.text)
        await self.anna.taps("Изменить ответ")
        await self.anna.says("Передумал")
        self.assertIn("исправляет ответ", self.oleg.last.text)

    async def test_text_without_context(self):
        await self.ask("Вопрос")
        await self.anna.says("просто текст")
        self.assertIn("нажмите под ним «Ответить»", self.anna.last.text)
        await self.oleg.says("ещё текст")
        self.assertIn("Чтобы задать вопрос, откройте ссылку", self.oleg.screen)

    async def test_block_is_silent(self):
        await self.ask("Гадость")
        await self.anna.taps("Заблокировать")
        count = len(self.anna.notes)
        await self.ask("Ещё гадость")
        self.assertIn("Отправил. Ответ придёт сюда", self.oleg.last.text)
        self.assertEqual(len(self.anna.notes), count)
        await self.anna.taps("Разблокировать")
        await self.ask("Извини")
        self.assertIn("Извини", self.anna.last.text)

    async def test_report_and_ban(self):
        admin = self.person("Админ")
        admin.id = admin.user["id"] = 555
        await admin.says("/start")
        await self.ask("Угроза")
        await self.anna.taps("Заблокировать")
        await self.anna.taps("Пожаловаться")
        self.assertIn("🚩 Жалоба\n\nУгроза", admin.last.text)
        self.assertNotIn("Олег", admin.last.text)
        await self.anna.taps("Запретить", note=admin.last)
        self.assertEqual(await self.db.value("SELECT sum(banned) FROM people"), 0, "чужая кнопка не сработает")
        await admin.taps("Запретить писать всем")
        dima = self.person("Дима")
        await dima.says("/start")
        code = await self.db.value("SELECT code FROM people WHERE id = ?", dima.id)
        await self.oleg.says(f"/start {code}")
        await self.oleg.says("Привет")
        self.assertIn("на вас пожаловались", self.oleg.last.text)

    async def test_limits(self):
        await self.ask("x")
        self.assertIn("Слишком коротко", self.oleg.last.text)
        await self.oleg.says("я" * 1001)
        self.assertIn("1001 знаков", self.oleg.last.text)
        await self.oleg.sends("voice")
        self.assertIn("Можно только текст", self.oleg.last.text)
        for i in range(5):
            await self.ask(f"Вопрос {i}")
        await self.ask("Шестой")
        self.assertIn("Подождите десять минут", self.oleg.last.text)
        await self.forward(minutes=11)
        await self.ask("Вопрос 1")
        self.assertIn("уже отправляли", self.oleg.last.text)
        await self.ask("Шестой")
        self.assertIn("Отправил", self.oleg.last.text)

    async def test_pause_and_new_link(self):
        await self.anna.says("/settings")
        await self.anna.taps("Поставить на паузу")
        self.assertIn("Вопросы: на паузе", self.anna.last.text)
        await self.oleg.says(f"/start {self.code}")
        self.assertIn("Аня сейчас не принимает вопросы", self.oleg.last.text)
        await self.anna.taps("Принимать вопросы")
        await self.anna.taps("Новая ссылка")
        await self.anna.taps("Сменить")
        await self.oleg.says(f"/start {self.code}")
        self.assertIn("Эта ссылка больше не работает", self.oleg.screen)

    async def test_own_link_and_greeting(self):
        await self.anna.says(f"/start {self.code}")
        self.assertIn("Это ваша собственная ссылка", self.anna.screen)
        await self.anna.says("/settings")
        await self.anna.taps("Изменить приветствие")
        await self.anna.says("Спросите про <Python>")
        await self.oleg.says(f"/start {self.code}")
        self.assertIn("«Спросите про <Python>»", self.oleg.last.text)
        await self.oleg.taps("Отмена")
        await self.oleg.says("передумал")
        self.assertNotIn("передумал", self.anna.screen)

    async def test_sender_is_forgotten(self):
        await self.ask("Старый вопрос")
        note = self.anna.last
        await self.forward(days=31)
        self.assertIsNone(await self.db.value("SELECT sender FROM questions"))
        await self.anna.taps("Заблокировать", note=note)
        self.assertIn("Связь с автором уже стёрта", self.tg.toasts[-1][0])
        await self.anna.taps("Ответить", note=note)
        await self.anna.says("Поздний ответ")
        self.assertIn("Отправить некому", self.anna.last.text)

    async def test_people_who_left(self):
        await self.oleg.says(f"/start {self.code}")
        self.tg.blocked.add(self.anna.id)
        await self.oleg.says("Ты тут?")
        self.assertIn("больше не пользуется ботом", self.oleg.last.text)
        self.tg.blocked.clear()
        await self.anna.says("/start")
        await self.ask("А теперь?")
        self.tg.blocked.add(self.oleg.id)
        await self.anna.taps("Ответить")
        await self.anna.says("Да")
        self.assertIn("остановил бота", self.anna.last.text)

    async def test_inbox(self):
        for i in range(5):
            await self.ask(f"Вопрос {i}")
        await self.forward(minutes=20)
        for i in range(5, 8):
            await self.ask(f"Вопрос {i}")
        await self.anna.says("/inbox")
        self.assertIn("8 вопросов ждут ответа", self.anna.last.text)
        await self.anna.taps("›")
        await self.anna.taps("Вопрос 0")
        await self.anna.taps("Удалить")
        await self.anna.says("/inbox")
        self.assertIn("7 вопросов", self.anna.last.text)

    async def test_strangers_cannot_touch(self):
        await self.ask("Секрет")
        note, dima = self.anna.last, self.person("Дима")
        await dima.says("/start")
        for label in ("Ответить", "Удалить", "Заблокировать"):
            await dima.taps(label, note=note)
        self.assertNotIn("Секрет", dima.screen)
        self.assertEqual(await self.db.value("SELECT state FROM questions"), "new")

    async def test_pictures(self):
        await self.ask("Как дела? 😀 " + "очень " * 100)
        await self.anna.taps("Ответить")
        await self.anna.says("Хорошо 👍\n" + "спасибо " * 110)
        await self.anna.taps("Картинка с ответом")
        self.assertEqual(self.anna.last.kind, "photo")
        await self.anna.says("/start")
        await self.anna.taps("Картинка для историй")
        self.assertEqual(self.anna.last.fields["photo"][0]["height"], 1920)

    async def test_link_is_random(self):
        codes = {await self.db.value("SELECT code FROM people WHERE id = ?", p.id) for p in (self.anna,)}
        for i in range(20):
            who = self.person(f"Гость {i}")
            await who.says("/start")
            codes.add(await self.db.value("SELECT code FROM people WHERE id = ?", who.id))
        self.assertEqual(len(codes), 21)
        self.assertTrue(all(len(c) >= 12 and c.isalnum() for c in codes))
        self.clock += timedelta(0)

    def test_clean(self):
        self.assertEqual(draw.clean("Привет 😀👍🏽, №5 − «ок»\n\n🇰🇿\nда"), "Привет , №5 − «ок»\nда")
        self.assertEqual(draw.clean("😀"), "…")


if __name__ == "__main__":
    unittest.main()
