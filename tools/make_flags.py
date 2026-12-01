"""Make the language flags of the lists (assets/flags/<code>.png) from the flag-icons set.

flag-icons (https://github.com/lipis/flag-icons) is MIT licensed. To run it again:

    npm pack flag-icons && tar xzf flag-icons-*.tgz        # gives package/flags/4x3/*.svg
    pip install cairosvg pillow
    python tools/make_flags.py package/flags/4x3

Every flag is 4:3, HEIGHT pixels high, with a thin grey border (white flags such as Japan
and England stay visible on a white list). The program scales it down to the text height.
"""

from __future__ import annotations

import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src import languages  # noqa: E402  pylint: disable=wrong-import-position

HEIGHT = 48
WIDTH = HEIGHT * 4 // 3
BORDER = (128, 128, 128, 160)


def main(svg_dir: str) -> None:
    """Write assets/flags/<code>.png for every language of src.languages."""
    import cairosvg  # pylint: disable=import-outside-toplevel,import-error  # only to make the flags
    from PIL import Image, ImageDraw  # pylint: disable=import-outside-toplevel

    out = ROOT / "assets" / "flags"
    out.mkdir(parents=True, exist_ok=True)
    for code, flag in sorted(languages.FLAGS.items()):
        svg = Path(svg_dir) / f"{flag}.svg"
        png = cairosvg.svg2png(url=str(svg), output_width=WIDTH, output_height=HEIGHT)
        image = Image.open(io.BytesIO(png)).convert("RGBA")
        ImageDraw.Draw(image).rectangle((0, 0, WIDTH - 1, HEIGHT - 1), outline=BORDER, width=2)
        image.save(out / languages.flag_file(code), optimize=True)
        print(f"{code}: {flag}.svg -> {languages.flag_file(code)}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "package/flags/4x3")
