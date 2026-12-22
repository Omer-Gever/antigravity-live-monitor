"""Create a labeled PNG from an audit's screens directory (Pillow only)."""

import argparse
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps


def font(size, bold=False):
    for family in (("segoeuib.ttf", "DejaVuSans-Bold.ttf") if bold
                   else ("segoeui.ttf", "DejaVuSans.ttf")):
        try:
            return ImageFont.truetype(family, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("screens", type=Path)
    parser.add_argument("--tab", required=True, choices=("codex", "overview"))
    parser.add_argument("--viewport", default="1440x900")
    parser.add_argument("--out", type=Path, help="Output PNG, default next to screens/")
    args = parser.parse_args()
    if not re.fullmatch(r"[1-9]\d*x[1-9]\d*", args.viewport):
        parser.error("Expected --viewport WxH")
    directory = args.screens.resolve()
    target = (args.out or directory.parent / f"contact_{args.tab}_{args.viewport}.png").resolve()
    if target.suffix.lower() != ".png" or not target.is_relative_to(Path(__file__).resolve().parent):
        parser.error("Choose a PNG output inside tests/visual/")
    files = [p / f"{args.tab}_{args.viewport}.png" for p in sorted(directory.iterdir())
             if p.is_dir() and re.match(r"^\d\d-", p.name)]
    if not files or not any(p.is_file() for p in files):
        parser.error("No matching screenshots")
    width, height = map(int, args.viewport.split("x"))
    tile_w = min(720, width)
    tile_h = round(tile_w * height / width)
    cols = min(len(files), 5)
    rows = (len(files) + cols - 1) // cols
    gap, caption, top = 24, 46, 92
    sheet = Image.new("RGB", (gap + cols * (tile_w + gap), top + rows * (tile_h + caption + gap)), "#edf0f4")
    draw = ImageDraw.Draw(sheet)
    title, label, small = font(36, True), font(22, True), font(20)
    draw.text((gap, 22), f"Token Monitor   /   {args.tab.title()}", font=title, fill="#172536")
    draw.text((sheet.width - gap, 48), f"{args.viewport}    |    {len(files)} themes",
              anchor="rm", font=small, fill="#435369")
    for i, file in enumerate(files):
        x = gap + (i % cols) * (tile_w + gap)
        y = top + (i // cols) * (tile_h + caption + gap)
        number, slug = file.parent.name.split("-", 1)
        draw.rectangle((x - 1, y - 1, x + tile_w, y + caption + tile_h), fill="white", outline="#ced6df")
        draw.text((x + 14, y + caption // 2), number, anchor="lm", font=label, fill="#2163a5")
        draw.text((x + 63, y + caption // 2), slug.replace("-", " ").title(),
                  anchor="lm", font=label, fill="#172536")
        if file.is_file():
            with Image.open(file) as image:
                thumb = ImageOps.contain(image.convert("RGB"), (tile_w, tile_h), Image.Resampling.LANCZOS)
                sheet.paste(thumb, (x, y + caption))
        else:
            draw.text((x + 14, y + caption + 12), "Missing screenshot", font=small, fill="#9d3b30")
    target.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(target)
    print(f"{target} ({cols} x {rows})")


if __name__ == "__main__":
    main()
