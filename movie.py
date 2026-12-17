"""Render case 21 and the pooled results, then check the interactive mobile layout."""

from pathlib import Path
import os
import subprocess
import sys
import tempfile
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent


def render(executable_path=None):
    with sync_playwright() as session:
        browser = session.chromium.launch(
            executable_path=executable_path, args=["--disable-dev-shm-usage"]
        )
        page = browser.new_page(
            viewport={"width": 800, "height": 1000}, device_scale_factor=1
        )
        issues = []
        page.on("pageerror", lambda exc: issues.append(str(exc)))
        url = (ROOT / "index.html").as_uri()
        page.goto(url + "?film=1&case=21")
        page.evaluate("document.fonts.ready")
        assert not issues, issues
        frames = []
        for step in [*range(5, 126, 10), 130]:
            page.evaluate("t => window.frame(t)", step)
            frames.append(page.screenshot())
            if step == 65:
                (ROOT / "Cover.png").write_bytes(frames[-1])
        if "--preview" in sys.argv:
            out = Path(tempfile.mkdtemp(prefix="flight-preview-"))
            print(out)
            for i, frame in enumerate(frames):
                (out / f"frame-{i}.png").write_bytes(frame)
        page.set_viewport_size({"width": 390, "height": 844})
        page.goto(url)
        assert page.locator("#pick option").count() == 60
        page.click("#next")
        page.click("#prev")
        page.select_option("#pick", "0")
        page.click("#lang")
        page.click("#play")
        page.wait_for_timeout(475)
        page.click("#play")
        page.locator("summary").click()
        if "--preview" in sys.argv:
            page.screenshot(path=str(out / "phone.png"), full_page=True)
        assert page.evaluate("document.documentElement.scrollWidth") == 390
        page.click("#results")
        assert "780" in page.locator("#vis").text_content()
        page.click("#results")
        assert not issues, issues
        browser.close()
        if "--preview" not in sys.argv:
            command = [
                "ffmpeg",
                "-y",
                "-loglevel",
                "error",
                "-f",
                "image2pipe",
                "-framerate",
                "5",
                "-vcodec",
                "png",
                "-i",
                "-",
                "-an",
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-vf",
                "fps=25",
                "-crf",
                "18",
                "-preset",
                "fast",
                "-threads",
                "3",
                "-movflags",
                "+faststart",
                str(ROOT / "Flight-History.mp4"),
            ]
            with subprocess.Popen(command, stdin=subprocess.PIPE) as proc:
                for i, frame in enumerate(frames):
                    proc.stdin.write(frame * (25 if i == 13 else 9))
                proc.stdin.close()
                if proc.wait() != 0:
                    raise RuntimeError("FFmpeg failed")


if __name__ == "__main__":
    render(os.environ.get("CHROMIUM"))
