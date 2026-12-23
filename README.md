<a id="top"></a>

<p align="center">
  <a href="https://rnsnwk-afk.github.io/anon-questions-bot/"><picture><source media="(max-width: 576px) and (prefers-color-scheme: light)" srcset="docs/look/compact-light.svg"><source media="(max-width: 576px)" srcset="docs/look/compact.svg"><source media="(prefers-color-scheme: light)" srcset="docs/look/cover-light.svg"><img src="docs/look/cover.svg" alt="Анонимные вопросы. Вопросы и ответы в Telegram" width="100%"></picture></a>
</p>

<p align="center">
  <a href="#demo"><img src="docs/look/open.svg" alt="Смотреть демо" height="42"></a> &nbsp;
  <a href="#start"><img src="docs/look/start.svg" alt="Запуск" height="42"></a> &nbsp;
  <a href="#more"><img src="docs/look/all.svg" alt="Другие боты" height="42"></a>
</p>

<p align="center">
  <strong>Ставите ссылку в профиль, вам пишут без имени. Отвечаете прямо в чате, а удачный ответ выкладываете картинкой в историю.</strong>
</p>

<p align="center">
  <a href="https://github.com/rnsnwk-afk/anon-questions-bot/actions/workflows/tests.yml"><img src="https://github.com/rnsnwk-afk/anon-questions-bot/actions/workflows/tests.yml/badge.svg" alt="Тесты"></a>
  <img src="https://img.shields.io/badge/Python-3776AB?logo=python&amp;logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/aiogram_3-2188ca?logo=telegram&amp;logoColor=white" alt="aiogram 3">
  <img src="https://img.shields.io/badge/SQLite-0b668d?logo=sqlite&amp;logoColor=white" alt="SQLite">
  <img src="https://img.shields.io/badge/Pillow-775cb8" alt="Pillow">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-lightgrey" alt="MIT"></a>
</p>

<p align="center">
  <picture><source media="(prefers-color-scheme: light)" srcset="docs/look/flow-light.svg"><img src="docs/look/flow.svg" alt="Поделись ссылкой · Получи вопрос · Ответь картинкой" width="100%"></picture>
</p>

<a id="demo"></a>

<p align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="docs/demo-phone.webp">
    <img src="docs/demo.webp" alt="Слева человек задаёт анонимный вопрос, справа хозяйка ссылки отвечает, и ответ сразу приходит спросившему" width="100%">
  </picture>
</p>

## <a><img src="docs/look/star.svg" width="34" alt="" align="absmiddle"></a>&nbsp; Что умеет

- **Ссылка случайная.** По ней нельзя узнать ваш номер в Telegram, а если надоест, её можно сменить.
- **Ответить** можно кнопкой или обычным ответом на сообщение.
- **Картинки для историй** 1080×1920: приглашение задать вопрос и карточка с ответом.
- **Блокировка без имени.** Человек больше не сможет вам писать, хотя вы так и не узнаете, кто это. Ему об этом не сообщат.
- **Защита от спама:** лимиты, жалоба владельцу бота, пауза в приёме вопросов.
- **Своё приветствие** для гостей.

<img src="docs/screens.webp" alt="Вопрос и ответ у хозяйки ссылки, тот же ответ у спросившего и картинка для истории" width="100%">

<a id="start"></a>

## <a><img src="docs/look/terminal.svg" width="34" alt="" align="absmiddle"></a>&nbsp; Запуск

<p align="center">
  <picture><source media="(prefers-color-scheme: light)" srcset="docs/look/terminal-light.svg"><img src="docs/look/terminal.svg" alt="Как склонировать репозиторий" width="100%"></picture>
</p>

Нужен Python 3.12 или новее и токен: откройте [@BotFather](https://t.me/BotFather), отправьте `/newbot` и придумайте имя.

```bash
git clone https://github.com/rnsnwk-afk/anon-questions-bot
cd anon-questions-bot
pip install -r requirements.txt
cp .env.example .env    # впишите сюда токен
python -m bot
```

Команды, описание и аватар бот поставит себе сам. Если описание или аватар у него уже есть, он их не тронет.

С Docker достаточно заполнить `.env` и выполнить `docker compose up -d`.

### Настройки

| В файле `.env` | По умолчанию | Что значит |
|---|---|---|
| `BOT_TOKEN` |  | Токен от [@BotFather](https://t.me/BotFather), обязательно |
| `ADMIN_ID` |  | Ваш номер в Telegram, чтобы получать жалобы. Узнать его можно у [@userinfobot](https://t.me/userinfobot) |
| `DB_PATH` | `data/bot.db` | Где хранить базу |

### Честно про анонимность

Чтобы доставить ответ, бот 30 дней помнит, от кого пришёл вопрос. Потом эта связь стирается. Тот, кому задали вопрос, её не видит, но тот, у кого запущен бот, технически может заглянуть в базу. Об этом написано и в справке самого бота.

## <a><img src="docs/look/plug.svg" width="34" alt="" align="absmiddle"></a>&nbsp; Как устроен

Python, [aiogram 3](https://docs.aiogram.dev) и SQLite, отдельный сервер базы не нужен. Картинки рисует Pillow: `bot/draw.py`. Диалоги лежат в `bot/app.py`, общий каркас в `bot/kit.py`: база, повторы при сбоях связи, защита от частых нажатий.

Тесты разговаривают с ботом через `tests/fake.py`. Это Telegram понарошку: он хранит чаты в памяти и отказывает там же, где отказал бы настоящий. Токен и интернет для них не нужны.

```bash
python -m unittest discover -s tests -t .
```

Лицензия MIT.

<p align="center">
  <img src="docs/look/line.svg" alt="" width="100%">
</p>

<details>

<summary><strong>Статистика проекта</strong></summary>

<p align="center">
  <a href="https://github.com/rnsnwk-afk/anon-questions-bot/commits/main"><img src="https://img.shields.io/github/last-commit/rnsnwk-afk/anon-questions-bot?style=flat&amp;color=d74b94" alt="Последний коммит"></a>
  <a href="https://github.com/rnsnwk-afk/anon-questions-bot/stargazers"><img src="https://img.shields.io/github/stars/rnsnwk-afk/anon-questions-bot?style=flat&amp;color=d74b94" alt="Звёзды"></a>
  <a href="https://github.com/rnsnwk-afk/anon-questions-bot/forks"><img src="https://img.shields.io/github/forks/rnsnwk-afk/anon-questions-bot?style=flat&amp;color=d74b94" alt="Форки"></a>
  <a href="https://github.com/rnsnwk-afk/anon-questions-bot/issues"><img src="https://img.shields.io/github/issues/rnsnwk-afk/anon-questions-bot?style=flat&amp;color=d74b94" alt="Открытые задачи"></a>
  <a href="https://github.com/rnsnwk-afk/anon-questions-bot/"><img src="https://img.shields.io/github/repo-size/rnsnwk-afk/anon-questions-bot?style=flat&amp;color=d74b94" alt="Размер репозитория"></a>
</p>

<p align="center">
  <a href="https://github.com/rnsnwk-afk/anon-questions-bot/graphs/contributors"><picture><source media="(prefers-color-scheme: light)" srcset="docs/showcase/chart-light.svg"><img src="docs/showcase/chart.svg" alt="Языки и коммиты проекта" width="100%"></picture></a>
</p>

<p align="center">
  <a href="https://github.com/rnsnwk-afk/anon-questions-bot/commits/main/"><picture><source media="(prefers-color-scheme: light)" srcset="docs/showcase/events-light.svg"><img src="docs/showcase/events.svg" alt="Коммиты за 30 дней" width="100%"></picture></a>
</p>

<p align="center">
  <a href="https://github.com/rnsnwk-afk/anon-questions-bot/commits/main/"><picture><source media="(prefers-color-scheme: light)" srcset="docs/showcase/grid-light.svg"><img src="docs/showcase/grid.svg" alt="Календарь коммитов" width="100%"></picture></a>
</p>

<p align="center">
  <sub>Графики на 23.12.2026 · <a href="docs/showcase/">Галерея оформления</a></sub>
</p>

</details>

<a id="more"></a>

<h3 align="center">Другие боты</h3>

<p align="center">
  <a href="https://github.com/rnsnwk-afk/quiz-bot"><img src="docs/look/tile-quiz-bot.svg" alt="Викторина" width="114"></a>
  <a href="https://github.com/rnsnwk-afk/shopping-list-bot"><img src="docs/look/tile-shopping-list-bot.svg" alt="Список покупок" width="114"></a>
  <a href="https://github.com/rnsnwk-afk/habit-bot"><img src="docs/look/tile-habit-bot.svg" alt="Привычки" width="114"></a>
  <a href="https://github.com/rnsnwk-afk/time-capsule-bot"><img src="docs/look/tile-time-capsule-bot.svg" alt="Капсула времени" width="114"></a>
  <a href="https://github.com/rnsnwk-afk/expense-bot"><img src="docs/look/tile-expense-bot.svg" alt="Расходы" width="114"></a>
  <a href="https://github.com/rnsnwk-afk/reminder-bot"><img src="docs/look/tile-reminder-bot.svg" alt="Напоминалка" width="114"></a>
  <a href="https://github.com/rnsnwk-afk/sticker-bot"><img src="docs/look/tile-sticker-bot.svg" alt="Стикер из фото" width="114"></a>
</p>

<p align="center">
  <a href="https://rnsnwk-afk.github.io/anon-questions-bot/">Страница проекта</a> &nbsp;·&nbsp; <a href="https://rnsnwk-afk.github.io/rnsnwk-afk/?category=everyday#catalog">Боты для жизни</a> &nbsp;·&nbsp; <a href="https://github.com/rnsnwk-afk/anon-questions-bot/discussions">Обсуждения</a> &nbsp;·&nbsp; <a href="https://github.com/rnsnwk-afk/anon-questions-bot/releases/tag/showcase-2026.12">Скачать оформление</a>
</p>

<p align="center">
  <a href="https://github.com/rnsnwk-afk">Все проекты</a> · <a href="https://github.com/rnsnwk-afk/anon-questions-bot/issues">Сообщить об ошибке</a> · <a href="LICENSE">MIT</a>
</p>

<p align="center">
  <a href="#top"><picture><source media="(prefers-color-scheme: light)" srcset="docs/look/footer-light.svg"><img src="docs/look/footer.svg" alt="Наверх" width="100%"></picture></a>
</p>
