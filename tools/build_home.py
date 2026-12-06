"""Generate the label homepage from the release records."""

from datetime import date
from html import escape
import json
from pathlib import Path
from string import Template
from urllib.parse import quote, urlsplit

from build_site import home_jsonld
from build_transport import render_transport, waveform


ROOT = Path(__file__).resolve().parents[1]


def signup_section(site):
    """Next-release teaser plus an email form that posts to any static form service."""
    upcoming = site.get("next_release")
    if not upcoming:
        return ""
    when = date.fromisoformat(upcoming["date"])
    action = site.get("newsletter", {}).get("action", "")
    live = bool(action)
    if live and (urlsplit(action).scheme != "https" or not urlsplit(action).netloc):
        raise ValueError("newsletter.action must be an absolute HTTPS URL")
    # Without an endpoint the form runs as a demo: script.js shows the confirmation and nothing is sent.
    note = "One email when the record lands. No other mail." if live else "Demo only: no email is sent or stored."
    form = (
        f'<form class="signup-form" method="post" action="{escape(action, quote=True) if live else "#"}"{"" if live else " data-demo"}>'
        '<label for="signup-email">Email address</label>'
        '<div class="signup-row"><input id="signup-email" name="email" type="email" required autocomplete="email" placeholder="you@example.com">'
        + ('<input name="_gotcha" type="text" tabindex="-1" autocomplete="off" aria-hidden="true" class="trap">' if live else "")
        + '<button class="pill primary" type="submit">Notify me</button></div>'
        f'<p class="signup-note">{note}</p></form>'
    )
    return (
        '<section id="next" class="next-release" aria-labelledby="next-title">'
        f'<div><p class="label-kicker">Coming {escape(when.strftime("%B %Y"))}</p>'
        f'<h2 id="next-title">{escape(upcoming["catalog"])}: {escape(upcoming["title"])}</h2>'
        f'<p>{escape(upcoming["blurb"])}</p></div>{form}</section>'
    )


def build_home(waveforms=None):
    # Catalogue order doubles as the listening order. The first sleeve is featured.
    records = [
        json.loads((ROOT / name).read_text(encoding="utf-8"))
        for name in ("tidal-lock.json", "release.json")
    ]
    rows = []
    sleeves = []
    peak_groups = []
    durations = []
    for index, record in enumerate(records):
        title, artist, genre, catalog = (
            escape(record[key], quote=True) for key in ("title", "artist", "genre", "catalog")
        )
        detail = "releases/" + quote(record["slug"], safe="") + "/"
        cover = quote(record["cover"])
        audio = quote(record["audio"])
        bars, duration = waveform(ROOT / record["audio"]) if waveforms is None else waveforms[record["slug"]]
        durations.append((record, duration))
        peak_id = f"peaks-{index}"
        peak_groups.append(f'<g id="{peak_id}">{bars}</g>')
        if index == 0:
            featured_duration = duration
        if index < 2:
            sleeves.append(
                f'<a class="record-sleeve sleeve-{index}" href="{detail}" aria-label="{title} by {artist}, release page">'
                f'<img src="{cover}" alt="" width="600" height="600"></a>'
            )
        rows.append(
            f'<li class="catalogue-row" data-audio="{audio}" data-title="{title}" data-artist="{artist}" '
            f'data-peaks="#{peak_id}" data-duration="{duration}">'
            f'<a class="record-name" href="{detail}"><img src="{cover}" alt="" width="64" height="64">'
            f'<span><strong>{title}</strong><span>{artist}</span></span></a>'
            f'<span class="record-genre">{genre}</span><span class="record-id">{catalog}</span>'
            f'<button class="row-play" data-track="{index}" type="button" aria-label="Play {title}" hidden>'
            f'<svg aria-hidden="true"><use href="#play"/></svg></button></li>'
        )
    featured = records[0]
    home_url = featured["canonical"].rsplit("/releases/", 1)[0] + "/"
    site = json.loads((ROOT / "site.json").read_text(encoding="utf-8"))
    template = Template((ROOT / "templates/home.html").read_text(encoding="utf-8"))
    homepage = template.substitute(
        sleeves="\n".join(sleeves), rows="\n".join(rows),
        featured_title=escape(featured["title"]), featured_artist=escape(featured["artist"]),
        featured_cover=quote(featured["cover"]),
        transport=render_transport(featured["title"], featured_duration, "".join(peak_groups) + '<use id="peaks" href="#peaks-0"/>'),
        featured_audio=quote(featured["audio"]), share_image=escape(home_url + "assets/previews/aftertone-records.jpg"),
        canonical=escape(home_url), signup=signup_section(site), jsonld=home_jsonld(durations),
    )
    (ROOT / "index.html").write_bytes(homepage.encode("utf-8"))


if __name__ == "__main__":
    build_home()
