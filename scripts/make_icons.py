"""Draw the app icons (a placeholder magnifier until there is a logo).

    python -S scripts/make_icons.py
"""

import os
import site
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
site.addsitedir(
    str(ROOT / ".venv" / ("Lib" if os.name == "nt" else "lib") / "site-packages")
)

from PIL import Image, ImageDraw  # noqa: E402

SIDE = 2048
GREEN = (15, 92, 74)
WHITE = (255, 255, 255)


def main() -> None:
    image = Image.new("RGB", (SIDE, SIDE), GREEN)
    draw = ImageDraw.Draw(image)
    # Kept inside the safe zone of maskable icons.
    draw.ellipse((640, 640, 1264, 1264), outline=WHITE, width=120)
    draw.line((1170, 1170, 1450, 1450), fill=WHITE, width=140)
    draw.ellipse((1380, 1380, 1520, 1520), fill=WHITE)
    public = ROOT / "web" / "public"
    public.mkdir(parents=True, exist_ok=True)
    for size in (192, 512):
        target = public / f"icon-{size}.png"
        image.resize((size, size), Image.Resampling.LANCZOS).save(target, optimize=True)
        print(f"{target.name}: {target.stat().st_size} bytes")


if __name__ == "__main__":
    main()
