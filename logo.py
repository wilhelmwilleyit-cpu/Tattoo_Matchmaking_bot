"""Генерирует 3 варианта логотипа InkFlow — 512x512 PNG."""
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from pathlib import Path
import math

OUT = Path(__file__).parent
SIZE = 512


def find_font(bold=True):
    """Ищет жирный шрифт на Windows."""
    candidates = [
        "C:/Windows/Fonts/segoeuib.ttf",  # Segoe UI Bold
        "C:/Windows/Fonts/arialbd.ttf",    # Arial Bold
        "C:/Windows/Fonts/calibrib.ttf",   # Calibri Bold
        "C:/Windows/Fonts/verdanab.ttf",
    ]
    for p in candidates:
        if Path(p).exists():
            return p
    return None


def draw_drop(draw, cx, cy, w, h, color):
    """Рисует каплю: круг + треугольник сверху."""
    # Основание капли — круг
    r = w // 2
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=color)
    # Верхушка — треугольник
    draw.polygon([
        (cx, cy - h // 2),
        (cx - r * 0.85, cy - r * 0.25),
        (cx + r * 0.85, cy - r * 0.25),
    ], fill=color)


# ============================================================
# Вариант 1: Чёрная капля с буквой "I" внутри — минимализм
# ============================================================
def make_v1():
    img = Image.new("RGB", (SIZE, SIZE), "white")
    d = ImageDraw.Draw(img)
    # Капля
    draw_drop(d, 256, 300, 380, 420, "black")
    # Буква "I"
    font_path = find_font(bold=True)
    if font_path:
        font = ImageFont.truetype(font_path, 280)
    else:
        font = ImageFont.load_default()
    text = "I"
    bbox = d.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    d.text((256 - tw // 2 - bbox[0], 320 - th // 2 - bbox[1]),
           text, fill="white", font=font)
    img.save(OUT / "logo_v1.png")
    print(f"  ✅ logo_v1.png (белый фон, чёрная капля, буква I)")


# ============================================================
# Вариант 2: Градиентная капля с "IF" (InkFlow) внутри
# ============================================================
def make_v2():
    img = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 255))
    # Градиент фиолетовый → чёрный (фон)
    bg = Image.new("RGB", (SIZE, SIZE))
    for y in range(SIZE):
        for x in range(SIZE):
            t = (x + y) / (2 * SIZE)
            r = int(30 + 80 * t)
            g = int(20 + 40 * t)
            b = int(60 + 140 * t)
            bg.putpixel((x, y), (r, g, b))
    img = bg.convert("RGBA")
    d = ImageDraw.Draw(img)
    # Светлая капля
    draw_drop(d, 256, 290, 360, 400, (245, 245, 255))
    # "IF"
    font_path = find_font(bold=True)
    font = ImageFont.truetype(font_path, 200) if font_path else ImageFont.load_default()
    text = "IF"
    bbox = d.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    d.text((256 - tw // 2 - bbox[0], 300 - th // 2 - bbox[1]),
           text, fill=(30, 20, 60), font=font)
    img.convert("RGB").save(OUT / "logo_v2.png")
    print(f"  ✅ logo_v2.png (градиент, капля, буквы IF)")


# ============================================================
# Вариант 3: Стилизованная "I" как тату-игла + капля внизу
# ============================================================
def make_v3():
    img = Image.new("RGB", (SIZE, SIZE), "white")
    d = ImageDraw.Draw(img)
    # Вертикальная линия (буква I)
    d.rectangle([236, 80, 276, 340], fill="black")
    # Верхняя горизонтальная черта
    d.rectangle([196, 80, 316, 100], fill="black")
    # Нижняя горизонтальная черта
    d.rectangle([196, 320, 316, 340], fill="black")
    # Капля внизу — как "наконечник"
    draw_drop(d, 256, 420, 90, 130, "black")
    img.save(OUT / "logo_v3.png")
    print(f"  ✅ logo_v3.png (белый фон, буква I-игла с каплей)")


if __name__ == "__main__":
    print("🎨 Генерирую логотипы InkFlow...")
    make_v1()
    make_v2()
    make_v3()
    print(f"\n📁 Готово в: {OUT}")
    print("📤 Загрузи выбранный в @BotFather через /setuserpic")