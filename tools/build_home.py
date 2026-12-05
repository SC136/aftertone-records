"""Generate the label homepage from the release records."""

from html import escape
import json
from pathlib import Path
from string import Template
from urllib.parse import quote


ROOT = Path(__file__).resolve().parents[1]


def build_home():
    # Catalogue order doubles as the listening order. The first sleeve is featured.
    records = [
        json.loads((ROOT / name).read_text(encoding="utf-8"))
        for name in ("tidal-lock.json", "release.json")
    ]
    rows = []
    sleeves = []
    for index, record in enumerate(records):
        title, artist, genre, catalog = (
            escape(record[key], quote=True) for key in ("title", "artist", "genre", "catalog")
        )
        detail = "releases/" + quote(record["slug"], safe="") + "/"
        cover = quote(record["cover"])
        audio = quote(record["audio"])
        if index < 2:
            sleeves.append(
                f'<a class="record-sleeve sleeve-{index}" href="{detail}" aria-label="{title} by {artist}, release page">'
                f'<img src="{cover}" alt="" width="600" height="600"></a>'
            )
        rows.append(
            f'<li class="catalogue-row" data-audio="{audio}" data-title="{title}" data-artist="{artist}">'
            f'<a class="record-name" href="{detail}"><img src="{cover}" alt="" width="64" height="64">'
            f'<span><strong>{title}</strong><span>{artist}</span></span></a>'
            f'<span class="record-genre">{genre}</span><span class="record-id">{catalog}</span>'
            f'<button class="row-play" data-track="{index}" type="button" aria-label="Play {title}" hidden>'
            f'<svg aria-hidden="true"><use href="#home-play"/></svg></button></li>'
        )
    featured = records[0]
    home_url = featured["canonical"].rsplit("/releases/", 1)[0] + "/"
    template = Template((ROOT / "templates/home.html").read_text(encoding="utf-8"))
    homepage = template.substitute(
        sleeves="\n".join(sleeves), rows="\n".join(rows),
        featured_title=escape(featured["title"]), featured_artist=escape(featured["artist"]),
        featured_audio=quote(featured["audio"]), share_image=escape(home_url + "assets/previews/aftertone-records.jpg"),
        canonical=escape(home_url),
    )
    (ROOT / "index.html").write_bytes(homepage.encode("utf-8"))


if __name__ == "__main__":
    build_home()
