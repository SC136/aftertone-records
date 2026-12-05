"""Shared audio analysis and transport markup for the catalogue and release pages."""

from array import array
from html import escape
from math import sqrt
from pathlib import Path
from string import Template
import subprocess
import sys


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


def render_transport(title, duration, peak_definitions):
    source = Path(__file__).resolve().parents[1] / "templates/transport.html"
    return Template(source.read_text(encoding="utf-8")).substitute(
        title=escape(title), duration=escape(duration), peak_definitions=peak_definitions,
    ).rstrip()
