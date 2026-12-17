"""One-frame slot camera. Drawing uses only the state at the current instant."""

from PIL import Image, ImageDraw, ImageFont
from functools import lru_cache


@lru_cache(None)
def f(size):
    return ImageFont.truetype("DejaVuSansMono.ttf", size)


@lru_cache(None)
def base():
    img = Image.new("RGB", (690, 340), "#0b1c29")
    d = ImageDraw.Draw(img)
    for i in range(9):
        x = 63 + i * 31
        y = 286 - i * 31
        d.line((x, 38, x, 286), "#284757")
        d.line((63, y, 311, y), "#284757")
        if i % 2 == 0:
            d.text((x, 301), str(i * 500), anchor="mm", font=f(13), fill="#cbdfef")
            d.text((55, y), str(i * 500), anchor="rm", font=f(13), fill="#cbdfef")
    for i in range(5):
        y = 286 - 62 * i
        d.line((394, y, 661, y), "#385567")
        d.text((385, y), str(i * 100 - 200), anchor="rm", font=f(13), fill="#cbdfef")
    for i in range(7):
        x = 394 + 44.5 * i
        d.line((x, 38, x, 286), "#284757")
        d.text((x, 301), str(i * 5), anchor="mm", font=f(13), fill="#cbdfef")
    for x, y, msg in [
        (131, 14, "North (m)"),
        (182, 326, "East (m)"),
        (427, 14, "Up (m)"),
        (529, 326, "Time (s)"),
    ]:
        d.text((x, y), msg, font=f(14), anchor="mm", fill="#e4f0ff")
    return img


def camera(v):
    t, e, n, u = v[:4]
    img = base().copy()
    d = ImageDraw.Draw(img)
    for x, y, c in [
        (63 + e * 0.062, 286 - n * 0.062, "#45f3d2"),
        (394 + t * 8.9, 162 - u * 0.62, "#ffc773"),
    ]:
        assert x >= 57 and x <= 669 and y >= 31 and y <= 292, (t, e, n, u)
        d.ellipse((x - 4, y - 4, x + 4, y + 4), fill=c)
    d.text((666, 15), f"{t:.1f} s", anchor="rm", font=f(19), fill="white")
    return img
