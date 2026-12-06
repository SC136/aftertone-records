"""Search and syndication files: JSON-LD, sitemap.xml, feed.xml and robots.txt."""

from datetime import date, datetime, timezone
from email.utils import format_datetime
from html import escape
import json
from pathlib import Path
from urllib.parse import quote, urljoin


ROOT = Path(__file__).resolve().parents[1]
CONFIGS = ("tidal-lock.json", "release.json")  # newest first, matching the catalogue


def seconds(duration):
    minutes, rest = duration.split(":")
    return int(minutes) * 60 + int(rest)


def iso_duration(duration):
    return f"PT{seconds(duration) // 60}M{seconds(duration) % 60}S"


def script_json(data):
    # "<" is escaped so release text can never close the script element.
    return '<script type="application/ld+json">' + json.dumps(data, ensure_ascii=False).replace("<", "\\u003c") + "</script>"


def home_url(release):
    return release["canonical"].rsplit("/releases/", 1)[0] + "/"


def recording(release, duration):
    canonical = release["canonical"]
    page = "../../"
    return {
        "@type": "MusicRecording",
        "name": release["title"],
        "url": canonical,
        "byArtist": {"@type": "MusicGroup", "name": release["artist"]},
        "publisher": {"@type": "Organization", "name": release["label"], "url": home_url(release)},
        "genre": release["genre"],
        "datePublished": release["released"],
        "duration": iso_duration(duration),
        "image": urljoin(canonical, page + quote(release["cover"])),
        "description": release["tagline"],
        "audio": {
            "@type": "AudioObject",
            "contentUrl": urljoin(canonical, page + quote(release["audio"])),
            "encodingFormat": "audio/mpeg",
            "duration": iso_duration(duration),
        },
    }


def release_jsonld(release, duration):
    return script_json({"@context": "https://schema.org", **recording(release, duration)})


def home_jsonld(releases):
    """releases: list of (config, duration) in catalogue order."""
    base = home_url(releases[0][0])
    name = releases[0][0]["label"]
    return script_json({"@context": "https://schema.org", "@graph": [
        {"@type": "WebSite", "name": name, "url": base},
        {"@type": "ItemList", "name": f"{name} catalogue", "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "item": recording(r, d)} for i, (r, d) in enumerate(releases)
        ]},
    ]})


def build_site():
    releases = [json.loads((ROOT / name).read_text(encoding="utf-8")) for name in CONFIGS]
    base = home_url(releases[0])
    newest = max(date.fromisoformat(r["released"]) for r in releases)

    urls = [(base, newest)] + [(r["canonical"], date.fromisoformat(r["released"])) for r in releases]
    sitemap = "".join(f"<url><loc>{escape(url)}</loc><lastmod>{day}</lastmod></url>\n" for url, day in urls)
    (ROOT / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + sitemap + "</urlset>\n",
        encoding="utf-8", newline="\n")

    items = []
    for r in releases:
        published = datetime.combine(date.fromisoformat(r["released"]), datetime.min.time(), timezone.utc)
        audio = urljoin(r["canonical"], "../../" + quote(r["audio"]))
        size = (ROOT / r["audio"]).stat().st_size
        items.append(
            f'<item><title>{escape(r["title"])} by {escape(r["artist"])}</title><link>{escape(r["canonical"])}</link>'
            f'<guid isPermaLink="true">{escape(r["canonical"])}</guid><pubDate>{format_datetime(published)}</pubDate>'
            f'<description>{escape(r["tagline"])}</description>'
            f'<enclosure url="{escape(audio)}" length="{size}" type="audio/mpeg"/></item>\n'
        )
    updated = format_datetime(datetime.combine(newest, datetime.min.time(), timezone.utc))
    (ROOT / "feed.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel>\n'
        f'<title>{escape(releases[0]["label"])}</title><link>{escape(base)}</link>'
        '<description>New singles from Aftertone Records.</description><language>en</language>'
        f'<lastBuildDate>{updated}</lastBuildDate><atom:link href="{escape(base)}feed.xml" rel="self" type="application/rss+xml"/>\n'
        + "".join(items) + "</channel></rss>\n", encoding="utf-8", newline="\n")

    (ROOT / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {base}sitemap.xml\n", encoding="utf-8", newline="\n")
    print("Built sitemap.xml, feed.xml, robots.txt")
