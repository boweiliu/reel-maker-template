"""Rebuild the Studio end card for reel edits from its HTML source."""

import argparse
import subprocess
from importlib import import_module
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright

BRAND = Path(__file__).resolve().parents[1] / "brand"
CHROMIUM = "/opt/fortress/tilion-fortress/tilion"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview", type=Path, help="Also save a PNG preview of the frame.")
    args = parser.parse_args()
    with TemporaryDirectory() as temporary:
        frame = Path(temporary) / "frame.png"
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(executable_path=CHROMIUM)
            page = browser.new_page(viewport={"width": 1080, "height": 1920})
            page.goto((BRAND / "studio-end-card.html").as_uri())
            page.locator("img").evaluate("image => image.decode()")
            page.screenshot(path=frame)
            browser.close()
        if args.preview:
            args.preview.write_bytes(frame.read_bytes())
        # This one-off renderer adds imageio-ffmpeg with uv --with, outside the app's own environment.
        ffmpeg = import_module("imageio_ffmpeg").get_ffmpeg_exe()
        subprocess.run(
            [ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-loop", "1",
             "-framerate", "30", "-i", str(frame), "-t", "2", "-an", "-c:v", "libx264",
             "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(BRAND / "studio-end-card.mp4")],
            check=True,
        )


if __name__ == "__main__":
    main()
