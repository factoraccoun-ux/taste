"""Contact sheet of rendered stills: python art/blender/sheet.py out_dir sheet.png [cols] [ids...]"""
import sys
from pathlib import Path
from PIL import Image, ImageDraw

out = Path(sys.argv[1]); dst = sys.argv[2]
cols = int(sys.argv[3]) if len(sys.argv) > 3 else 4
ids = sys.argv[4:]
dirs = [out / i for i in ids] if ids else sorted(p for p in out.iterdir() if (p / "still.png").exists())
ims = [Image.open(d / "still.png").convert("RGB") for d in dirs if (d / "still.png").exists()]
if not ims:
    sys.exit("no stills")
w = 360; h = round(w * ims[0].height / ims[0].width)
rows = (len(ims) + cols - 1) // cols
sheet = Image.new("RGB", (cols * w, rows * h), (14, 13, 12))
dr = ImageDraw.Draw(sheet)
for i, (im, d) in enumerate(zip(ims, dirs)):
    x, y = (i % cols) * w, (i // cols) * h
    sheet.paste(im.resize((w, h), Image.LANCZOS), (x, y))
    dr.text((x + 6, y + 4), d.name, fill=(200, 200, 200))
sheet.save(dst)
print(dst, sheet.size)
