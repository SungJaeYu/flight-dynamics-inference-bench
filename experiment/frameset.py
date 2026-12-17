"""Render any camera frame from its time and reference position."""

from pathlib import Path
import csv
from PIL import Image, ImageDraw, ImageFont
from camera import camera, f

P = Path(__file__).resolve().parents[1] / "data"


def art(a):
    im = Image.new("RGB", (720, 360), "#0b1c29")
    d = ImageDraw.Draw(im)
    for i in range(9):
        x = 58 + i * 34
        y = 302 - i * 34
        d.line((x, 30, x, 302), "#284757")
        d.line((58, y, 330, y), "#284757")
        if i % 2 == 0:
            d.text(
                (x, 317), str(-1000 + i * 1000), font=f(12), anchor="mm", fill="white"
            )
            d.text(
                (50, y), str(-1000 + i * 1000), font=f(12), anchor="rm", fill="white"
            )
    for i in range(7):
        y = 302 - 42 * i
        d.line((421, y, 690, y), "#284757")
        d.text((410, y), str(-1500 + i * 500), font=f(12), anchor="rm", fill="white")
        x = 421 + i * 44.8
        d.line((x, 50, x, 302), "#284757")
        d.text((x, 317), str(i * 5), font=f(12), anchor="mm", fill="white")
    for x, y, t in [
        (119, 14, "North (m)"),
        (189, 342, "East (m)"),
        (462, 18, "Up (m)"),
        (550, 342, "Time (s)"),
        (660, 18, f"{a[0]:.1f} s"),
    ]:
        d.text((x, y), t, font=f(14), fill="white", anchor="mm")
    for x, y, c in [
        (92 + a[1] * 0.034, 268 - a[2] * 0.034, "#45f3d2"),
        (421 + a[0] * 8.96, 176 - a[3] * 0.084, "#ffc773"),
    ]:
        assert 50 < x < 700 and 24 < y < 307, (x, y)
        d.ellipse((x - 4, y - 4, x + 4, y + 4), fill=c)
    return im


def render(row):
    fn = camera if row["layout"] == "small" else art
    return fn([float(row[k]) for k in ["t", "east", "north", "up"]])


def main():
    import hashlib

    folder = P / "frames"
    folder.mkdir(exist_ok=True)
    with open(P / "frame_data.csv") as file:
        for row in csv.DictReader(file):
            im = render(row)
            assert hashlib.sha256(im.tobytes()).hexdigest() == row["rgb_sha256"], row[
                "image"
            ]
            im.save(folder / row["image"])


if __name__ == "__main__":
    main()
