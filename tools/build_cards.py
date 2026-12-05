"""Render the three social preview JPEGs. Requires Pillow, fontTools, and Brotli."""

from functools import lru_cache
from io import BytesIO
import json
from pathlib import Path

from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont, ImageOps


ROOT = Path(__file__).resolve().parents[1]
SIZE = (1200, 630)
CREAM = "#f5f1e4"
INK = "#23241f"
ORANGE = "#fa754a"
SERIF = "instrument-serif-regular"
SANS = "dm-sans-variable"


@lru_cache(maxsize=2)
def font_bytes(family):
    with TTFont(ROOT / "assets/fonts" / (family + ".woff2")) as compressed:
        compressed.flavor = None
        data = BytesIO()
        compressed.save(data)
    return data.getvalue()


def font(family, size):
    return ImageFont.truetype(BytesIO(font_bytes(family)), size)


def fitted_text(draw, position, value, family, size, width, color):
    face = font(family, size)
    measured = draw.textlength(value, font=face)
    if measured > width:
        face = font(family, max(1, int(size * width / measured)))
    draw.text(position, value, fill=color, font=face, anchor="lt")


def label_mark(image, xy, color):
    # Match the four inclined ellipses of assets/aftertone.svg.
    mark = Image.new("RGBA", (176, 176))
    pen = ImageDraw.Draw(mark)
    for x in (52, 76, 100, 124):
        pen.ellipse((x - 24, 24, x + 24, 152), outline=color, width=10)
    mark = mark.rotate(-27, resample=Image.Resampling.BICUBIC).resize((48, 48), Image.Resampling.LANCZOS)
    image.paste(mark, xy, mark)


def source(path, dimensions, center=(0.5, 0.5)):
    with Image.open(ROOT / path) as photo:
        return ImageOps.fit(photo.convert("RGB"), dimensions, Image.Resampling.LANCZOS, centering=center)


def label_header(image, dark=False):
    color = CREAM if dark else INK
    label_mark(image, (54, 42), color)
    pen = ImageDraw.Draw(image)
    fitted_text(pen, (115, 54), "Aftertone Records", SANS, 26, 380, color)


def release_card(release, split):
    if split:
        image = Image.new("RGB", SIZE, "#08212a")
        image.paste(source(release["hero"], (590, 630), (0.79, 0.5)), (610, 0))
        accent = "#97dcdb"
        title_width = 505
    else:
        image = source(release["hero"], SIZE, (0.77, 0.46))
        # Keep the type readable while the artwork stays visible at the right.
        alpha = Image.new("L", (1200, 1))
        alpha.putdata([int(192 * max(0, 1 - x / 770)) for x in range(1200)])
        image.paste(Image.new("RGB", SIZE, "#120f0d"), (0, 0), alpha.resize(SIZE))
        accent = ORANGE
        title_width = 640
    label_header(image, dark=True)
    pen = ImageDraw.Draw(image)
    fitted_text(pen, (60, 204), release["catalog"], SANS, 24, 180, accent)
    fitted_text(pen, (56, 258), release["title"], SERIF, 133, title_width, CREAM)
    fitted_text(pen, (61, 411), release["artist"], SANS, 47, title_width, CREAM)
    pen.line((60, 529, 535, 529), fill=accent, width=2)
    fitted_text(pen, (60, 550), release["genre"], SANS, 25, 470, CREAM)
    return image


def home_card(releases):
    image = Image.new("RGB", SIZE, CREAM)
    pen = ImageDraw.Draw(image)
    label_mark(image, (54, 42), INK)
    fitted_text(pen, (115, 54), "Independent electronic label", SANS, 26, 545, INK)
    fitted_text(pen, (55, 173), "Aftertone", SERIF, 132, 540, INK)
    fitted_text(pen, (55, 303), "Records", SERIF, 132, 500, INK)
    draw_width = pen.textlength("Records", font=font(SERIF, 132))
    pen.ellipse((63 + draw_width, 387, 81 + draw_width, 405), fill=ORANGE)
    pen.line((60, 529, 532, 529), fill="#b8b4a6", width=2)
    fitted_text(pen, (60, 550), "Original electronic music, built in code.", SANS, 25, 495, INK)
    # Keep both sleeve titles visible where the upper sleeve overlaps the lower one.
    for release, x, y in [(releases[0], 610, 223), (releases[1], 805, 65)]:
        cover = source(release["cover"], (330, 330))
        pen.rectangle((x + 6, y + 7, x + 336, y + 337), fill="#a9a799")
        image.paste(cover, (x, y))
    return image


def build_cards():
    output = ROOT / "assets/previews"
    output.mkdir(parents=True, exist_ok=True)
    releases = [json.loads((ROOT / name).read_text(encoding="utf-8")) for name in ("release.json", "tidal-lock.json")]
    cards = {"aftertone-records": home_card(releases)}
    for i, release in enumerate(releases):
        cards[release["slug"]] = release_card(release, split=(i == 1))
    exif = Image.Exif()
    exif[0x8769] = {0xA001: 1}  # Exif ColorSpace = sRGB.
    for slug, card in cards.items():
        target = output / (slug + ".jpg")
        card.save(target, "JPEG", quality=90, optimize=True, progressive=False, subsampling=0, exif=exif)
        print(f"Built {target.relative_to(ROOT).as_posix()}")


if __name__ == "__main__":
    build_cards()
