"""Draws the launcher icons for the apps added after the first two (employee, salesman, fleet driver).
Run from mobile/: python3 scripts/make_icons.py   (needs Pillow). The PNGs it writes are committed."""
import os
from PIL import Image, ImageChops, ImageDraw

SIZES = {"mdpi": 48, "hdpi": 72, "xhdpi": 96, "xxhdpi": 144, "xxxhdpi": 192}
S = 2048  # drawn big, then scaled down for smooth edges
ROOT = os.path.join(os.path.dirname(__file__), "..", "resources")
WHITE = (255, 255, 255, 255)

# top colour, bottom colour of the vertical gradient
PALETTE = {
	"employee": ((59, 94, 190), (28, 44, 110)),
	"salesman": ((217, 119, 6), (124, 58, 8)),
	"fleet": ((71, 85, 105), (30, 41, 59)),
}


def u(v):  # 0..512 design units -> big canvas pixels
	return round(v * S / 512)


def background(top, bottom):
	img = Image.new("RGBA", (S, S))
	px = ImageDraw.Draw(img)
	for y in range(S):
		t = y / (S - 1)
		px.line([(0, y), (S, y)], fill=tuple(round(a + (b - a) * t) for a, b in zip(top, bottom)) + (255,))
	mask = Image.new("L", (S, S), 0)
	ImageDraw.Draw(mask).rounded_rectangle([0, 0, S - 1, S - 1], radius=u(96), fill=255)
	img.putalpha(mask)
	return img


def glyph_employee(d, ink):
	d.ellipse([u(176), u(92), u(336), u(252)], fill=WHITE)  # head
	d.rounded_rectangle([u(110), u(284), u(402), u(430)], radius=u(70), fill=WHITE)  # shoulders
	d.rounded_rectangle([u(206), u(318), u(306), u(344)], radius=u(13), fill=ink)  # id badge slot


def glyph_salesman(d, ink):
	d.arc([u(190), u(96), u(322), u(228)], 180, 360, fill=WHITE, width=u(26))  # handle
	d.rectangle([u(190), u(160), u(216), u(228)], fill=WHITE)
	d.rectangle([u(296), u(160), u(322), u(228)], fill=WHITE)
	d.rounded_rectangle([u(86), u(200), u(426), u(412)], radius=u(36), fill=WHITE)  # case
	d.rectangle([u(86), u(280), u(426), u(296)], fill=ink)  # seam
	d.rounded_rectangle([u(228), u(262), u(284), u(318)], radius=u(10), fill=ink)  # clasp


def glyph_fleet(d, ink):
	d.ellipse([u(96), u(96), u(416), u(416)], outline=WHITE, width=u(34))  # rim
	d.ellipse([u(226), u(226), u(286), u(286)], fill=WHITE)  # hub
	d.rectangle([u(122), u(232), u(390), u(280)], fill=WHITE)  # horizontal spoke
	d.rectangle([u(232), u(280), u(280), u(410)], fill=WHITE)  # lower spoke


GLYPHS = {"employee": glyph_employee, "salesman": glyph_salesman, "fleet": glyph_fleet}


def build(name):
	top, bottom = PALETTE[name]
	img = background(top, bottom)
	layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
	GLYPHS[name](ImageDraw.Draw(layer), bottom + (255,))
	img = Image.alpha_composite(img, layer)
	img.resize((512, 512), Image.LANCZOS).save(os.path.join(ROOT, f"{name}-512.png"))
	for density, px in SIZES.items():
		folder = os.path.join(ROOT, name, f"mipmap-{density}")
		os.makedirs(folder, exist_ok=True)
		square = img.resize((px, px), Image.LANCZOS)
		square.save(os.path.join(folder, "ic_launcher.png"))
		circle = Image.new("L", (px * 4, px * 4), 0)
		ImageDraw.Draw(circle).ellipse([0, 0, px * 4 - 1, px * 4 - 1], fill=255)
		round_icon = Image.new("RGBA", (px, px), (0, 0, 0, 0))
		round_icon.paste(img.resize((px, px), Image.LANCZOS), (0, 0), circle.resize((px, px), Image.LANCZOS))
		round_icon.save(os.path.join(folder, "ic_launcher_round.png"))


if __name__ == "__main__":
	for key in PALETTE:
		build(key)
		print("icons for", key)
