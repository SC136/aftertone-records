"""Build the release page and press kit from release.json. Requires Python 3 and FFmpeg."""

from array import array
from datetime import date
from html import escape
import json
from math import sqrt
from pathlib import Path
from string import Template
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.parse import quote, urljoin, urlsplit
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parents[1]
KIT = "assets/press-kit.zip"
PLATFORMS = {
    "spotify": ("Spotify", "https://open.spotify.com/search/"),
    "apple-music": ("Apple Music", "https://music.apple.com/us/search?term="),
    "youtube-music": ("YouTube Music", "https://music.youtube.com/search?q="),
    "soundcloud": ("SoundCloud", "https://soundcloud.com/search/sounds?q="),
    "bandcamp": ("Bandcamp", "https://bandcamp.com/search?q="),
}


def asset(relative_path):
    path = (ROOT / relative_path).resolve()
    path.relative_to(ROOT)
    if not path.is_file():
        raise FileNotFoundError(path)
    return path


def waveform(audio):
    rate = 8000
    result = subprocess.run([
        "ffmpeg", "-nostdin", "-v", "error", "-i", str(audio), "-map", "0:a:0",
        "-ac", "1", "-ar", str(rate), "-f", "s16le", "pipe:1",
    ], stdout=subprocess.PIPE, check=True)
    samples = array("h")
    samples.frombytes(result.stdout)
    if sys.byteorder != "little":
        samples.byteswap()
    if not samples:
        raise ValueError(f"No audio samples in {audio}")

    count = min(200, len(samples))
    strengths = []
    for i in range(count):
        window = samples[i * len(samples) // count:(i + 1) * len(samples) // count]
        rms = sqrt(sum(sample * sample for sample in window) / len(window))
        peak = max(abs(sample) for sample in window)
        strengths.append(0.7 * rms + 0.3 * peak)

    ceiling = max(strengths) or 1
    bars = []
    for i, strength in enumerate(strengths):
        height = max(2, round(42 * strength / ceiling))
        x = (i + 0.5) * 720 / count - 1
        bars.append(f'<rect x="{x:.1f}" y="{(44 - height) / 2:g}" width="2" height="{height}" rx="1"/>')
    minutes, seconds = divmod(round(len(samples) / rate), 60)
    return "".join(bars), f"{minutes}:{seconds:02}"


def streaming_section(release):
    links = release.get("streaming_links", {})
    unknown = links.keys() - PLATFORMS.keys()
    if unknown:
        raise ValueError(f"Unknown streaming platforms: {', '.join(sorted(unknown))}")

    note = ""
    if not links and release.get("demo_streaming_links"):
        query = quote(f'{release["artist"]} {release["title"]}', safe="")
        links = {key: search + query for key, (_, search) in PLATFORMS.items()}
        note = '<p class="streaming-note">Demo links search each platform for this release.</p>'
    if not links:
        return ""

    buttons = []
    for key, url in links.items():
        label = PLATFORMS[key][0]
        parsed = urlsplit(url)
        if parsed.scheme != "https" or not parsed.hostname:
            raise ValueError(f"{label} link must be an absolute HTTPS URL")
        buttons.append(
            f'<a class="pill platform-link" href="{escape(url, quote=True)}" target="_blank" '
            f'rel="noopener" aria-label="{label} (opens in a new tab)">'
            f'<svg aria-hidden="true" viewBox="0 0 24 24"><use href="assets/platforms.svg#{key}"/></svg>'
            f'{label}</a>'
        )
    return (
        '<section class="streaming" aria-labelledby="streaming-title">'
        '<h2 id="streaming-title">Listen on</h2>'
        f'<div class="platform-links">{"".join(buttons)}</div>{note}</section>'
    )


def build():
    release = json.loads((ROOT / "release.json").read_text(encoding="utf-8"))
    audio, cover, hero = (asset(release[key]) for key in ("audio", "cover", "hero"))
    released = date.fromisoformat(release["released"])
    canonical = release["canonical"]
    if urlsplit(canonical).scheme not in ("https", "http") or not urlsplit(canonical).netloc:
        raise ValueError("canonical must be an absolute HTTP or HTTPS URL")

    bars, duration = waveform(audio)
    fields = {key: release[key] for key in ("title", "artist", "label", "catalog", "genre", "bpm", "key", "tagline")}
    fields.update({
        "year": released.year, "released": released.strftime("%b %d, %Y"), "duration": duration,
        "audio": quote(audio.relative_to(ROOT).as_posix()), "cover": quote(cover.relative_to(ROOT).as_posix()),
        "hero": quote(hero.relative_to(ROOT).as_posix()), "kit": KIT, "canonical": canonical,
    })
    fields["share_image"] = urljoin(canonical, fields["cover"])
    fields["hero_alt"] = release.get("hero_alt", "")
    tokens = {key: escape(str(value), quote=True) for key, value in fields.items()}
    tokens["notes"] = "\n".join(f"<p>{escape(note)}</p>" for note in release["notes"])
    tokens["credits"] = "\n".join(
        f'<div><dt>{escape(credit["role"])}</dt><dd>{escape(credit["name"])}</dd></div>' for credit in release["credits"]
    )
    tokens["waveform"] = bars
    tokens["streaming"] = streaming_section(release)
    template = Template((ROOT / "templates/page.html").read_text(encoding="utf-8"))
    page = template.substitute(tokens)

    press = [
        f'{fields["artist"]} — {fields["title"]}', fields["tagline"], "",
        f'{fields["label"]} / {fields["catalog"]} / {fields["released"]}',
        f'{fields["genre"]} / {fields["duration"]} / {fields["bpm"]} BPM / {fields["key"]}',
        "", *release["notes"], "", "Credits",
        *(f'{credit["role"]}: {credit["name"]}' for credit in release["credits"]), "",
        *([release["production_note"], ""] if release.get("production_note") else []), canonical, "",
    ]
    with TemporaryDirectory(dir=ROOT) as temporary:
        staging = Path(temporary)
        (staging / "index.html").write_bytes(page.encode("utf-8"))
        with ZipFile(staging / "kit.zip", "w") as kit:
            # Use the release date so identical inputs yield identical downloads.
            stamp = (max(released.year, 1980), released.month, released.day, 0, 0, 0)
            for source in (cover, audio):
                kit.writestr(ZipInfo(source.name, stamp), source.read_bytes(), ZIP_STORED)
            kit.writestr(ZipInfo("release-notes.txt", stamp), "\n".join(press).encode("utf-8"), ZIP_DEFLATED)
        (ROOT / KIT).parent.mkdir(exist_ok=True)
        (staging / "kit.zip").replace(ROOT / KIT)
        (staging / "index.html").replace(ROOT / "index.html")
    print(f'Built index.html and {KIT} for {fields["artist"]} — {fields["title"]} ({duration}).')


if __name__ == "__main__":
    build()
