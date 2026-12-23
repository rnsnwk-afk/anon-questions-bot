"""Картинки для историй: 1080×1920, по краям оставлено место под кнопки приложений."""
from __future__ import annotations

import unicodedata

from PIL import Image

from bot.canvas import Canvas

W, H = 1080, 1920
TOP, BOTTOM = "#ff5f6d", "#7a3cff"  # цвета фона сверху и снизу
INK, SOFT = "#1c1033", "#7c6f96"
BOX, PAD = 912, 56  # ширина карточки и отступ внутри неё


def clean(text: str) -> str:
    """В шрифте нет эмодзи, поэтому на картинке они стали бы пустыми квадратами. Убираем их."""
    kept = "".join(c for c in text if unicodedata.category(c) not in ("So", "Sk", "Cs", "Co", "Cn", "Cf") or c in "№°")
    lines = [" ".join(line.split()) for line in kept.replace("\ufe0f", "").splitlines()]
    return "\n".join(line for line in lines if line) or "…"


def background() -> Canvas:
    """Плавный переход по диагонали: маска из двух градиентов, вертикального и горизонтального."""
    c = Canvas(W, H, TOP)
    down = Image.linear_gradient("L")
    slope = Image.blend(down, down.transpose(Image.Transpose.ROTATE_90), 0.35).resize(c.image.size, Image.Resampling.BICUBIC)
    c.image.paste(Image.new("RGB", c.image.size, BOTTOM), mask=slope)
    return c


def fitted(text: str, sizes: tuple[int, ...], font: str, width: float, lines: int) -> tuple[int, list[str]]:
    """Самый крупный размер, при котором текст влезает. Совсем длинный обрезается."""
    for size in sizes:
        rows = Canvas.wrap(text, size, font, width)
        if len(rows) <= lines:
            return size, rows
    rows = rows[:lines]
    rows[-1] = Canvas.fit(rows[-1] + " …", sizes[-1], font, width)
    return sizes[-1], rows


def answer(question: str, reply: str, name: str, address: str) -> bytes:
    c, x = background(), (W - BOX) / 2
    inner = BOX - 2 * PAD
    q_size, q_rows = fitted(clean(question), (60, 52, 44, 38), "Onest-Bold", inner, 8)
    a_size, a_rows = fitted(clean(reply), (54, 46, 40, 34), "Onest-Regular", inner, 13)
    q_step, a_step = q_size * 1.24, a_size * 1.32
    q_height, a_height = 150 + q_step * len(q_rows) + 26, a_step * len(a_rows) + 2 * PAD - 6
    y = max(230, (H - q_height - a_height) / 2 - 20)

    c.rect(x, y, BOX, q_height + a_height, "white", 56)
    c.rect(x, y, BOX, q_height, INK, 56)
    c.rect(x, y + q_height - 56, BOX, 56, INK)
    c.text(x + PAD, y + 84, "Анонимный вопрос", 34, "#b9a8e6", "Onest-Bold")
    for i, row in enumerate(q_rows):
        c.text(x + PAD, y + 150 + q_step * (i + 0.42), row, q_size, "white", "Onest-Bold")
    top = y + q_height + PAD - 4
    for i, row in enumerate(a_rows):
        c.text(x + PAD, top + a_step * i + a_size, row, a_size, INK)
    c.text(W / 2, y + q_height + a_height + 84, clean(name), 44, "white", "Onest-Bold", "ms", BOX)
    c.text(W / 2, y + q_height + a_height + 136, f"Спросить меня: {address}", 32, "#f3e9ff", anchor="ms", limit=BOX)
    return c.png()


def invitation(hello: str, name: str) -> bytes:
    """Приглашение: пустое поле, которое хочется заполнить."""
    c, x = background(), (W - BOX) / 2
    size, rows = fitted(clean(hello), (84, 72, 60, 50), "Unbounded-Bold", BOX, 5)
    step = size * 1.2
    y = 620 - step * len(rows) / 2
    for i, row in enumerate(rows):
        c.text(W / 2, y + step * i + size, row, size, "white", "Unbounded-Bold", "ms")
    top = y + step * len(rows) + 90
    c.rect(x, top, BOX, 300, "white", 56)
    c.text(x + PAD, top + 100, "Напишите что угодно…", 46, "#a79bbd")
    c.text(x + PAD, top + 246, "Имя не покажут", 34, SOFT)
    c.rect(x + BOX - PAD - 108, top + 172, 108, 88, BOTTOM, 44)
    arrow = x + BOX - PAD - 54
    c.line([(arrow, top + 238), (arrow, top + 198)], "white", 9)
    c.line([(arrow - 18, top + 214), (arrow, top + 196), (arrow + 18, top + 214)], "white", 9)
    c.text(W / 2, top + 400, clean(name), 44, "white", "Onest-Bold", "ms", BOX)
    c.text(W / 2, top + 470, "ссылка ниже", 34, "#f3e9ff", anchor="ms")
    for i in range(3):
        c.line([(W / 2 - 24, top + 510 + i * 26), (W / 2, top + 532 + i * 26), (W / 2 + 24, top + 510 + i * 26)], ("#ffffff", "#e7d6ff", "#cdb0ff")[i], 8)
    return c.png()
