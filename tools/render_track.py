"""Render Low Orbit from original synthesis. Requires NumPy, SciPy and FFmpeg."""

from pathlib import Path
import subprocess

import numpy as np
from scipy.signal import butter, sosfilt


RATE = 44100
BEAT = 60 / 78
TAU = 2 * np.pi
DURATION = 76
RNG = np.random.default_rng(2711)
mix = np.zeros((DURATION * RATE, 2), dtype=np.float32)
space = np.zeros_like(mix)


def time(seconds):
    return np.arange(round(seconds * RATE)) / RATE


def hz(note):
    return 440 * 2 ** ((note - 69) / 12)


def place(when, wave, pan=0, send=0):
    start = round(when * RATE)
    length = min(len(wave), len(mix) - start)
    if length <= 0:
        return
    angle = (pan + 1) * np.pi / 4
    sample = wave[:length, None] * np.array([np.cos(angle), np.sin(angle)])
    mix[start:start + length] += sample
    if send:
        space[start:start + length] += sample * send


def noise(t, low, high):
    filt = butter(2, [low, high], fs=RATE, btype="bandpass", output="sos")
    return sosfilt(filt, RNG.normal(size=len(t)))


def pad(when, chord, level):
    t = time(4 * BEAT + 1.4)
    envelope = (1 - np.exp(-4 * t)) * np.exp(-3.7 * np.maximum(t - 3.75 * BEAT, 0))
    for i, note in enumerate(chord):
        for side in [-1, 1]:
            phase = TAU * hz(note) * 2 ** (side * 4.5 / 1200) * t + RNG.uniform(0, TAU)
            tone = np.sin(phase) + 0.25 * np.sin(phase * 2) + 0.12 * np.sin(phase * 3)
            drift = 0.84 + 0.16 * np.sin(TAU * 0.24 * t + i + when * 0.24)
            place(when, level * tone * drift * envelope, side * (0.35 + 0.10 * i), 0.14)


def bell(when, note, level, pan):
    t = time(3.1)
    phase = TAU * hz(note) * t
    attack = (1 - np.exp(-115 * t))
    wave = np.sin(phase + 1.1 * np.exp(-5 * t) * np.sin(2 * phase))
    wave += 0.24 * np.exp(-3.5 * t) * np.sin(phase * 3.002)
    place(when, wave * attack * np.exp(-2.75 * t) * level, pan, 0.55)


def bass(when, note, beats, level):
    t = time(beats * BEAT)
    phase = TAU * hz(note) * t
    env = np.minimum(t / 0.018, 1) * np.clip((t[-1] - t) / 0.12, 0, 1)
    tone = np.sin(phase) + 0.35 * np.sin(2 * phase) + 0.14 * np.sin(3 * phase)
    place(when, level * env * (0.75 + 0.25 * np.exp(-3 * t)) * tone)


def kick(when, level):
    t = time(0.48)
    phase = TAU * (45.5 * t + 65 * (1 - np.exp(-30 * t)) / 30)
    body = np.sin(phase) * (1 - np.exp(-240 * t)) * np.exp(-10 * t)
    place(when, level * (body + 0.14 * noise(t, 900, 4100) * np.exp(-90 * t)))


def snare(when, level):
    t = time(0.35)
    burst = noise(t, 750, 8200) * np.exp(-18 * t)
    burst += 0.27 * np.sin(TAU * (174 * t + 0.6 * (1 - np.exp(-45 * t)))) * np.exp(-21 * t)
    place(when, burst * level * (1 - np.exp(-450 * t)), 0.08, 0.30)


# F#m9, Dmaj9, Amaj9, E6/9. Each motif uses beat offsets, MIDI pitches and velocities.
chords = [(54, 57, 61, 64, 68), (50, 57, 61, 64, 66), (52, 56, 59, 61, 69), (52, 56, 61, 66, 71)]
roots = [30, 38, 33, 40]
motifs = [
    [(0.5, 76, .17), (1.75, 73, .13), (3.25, 71, .11)],
    [(0.25, 69, .15), (2.5, 73, .14), (3.5, 76, .09)],
    [(0.5, 71, .15), (1.25, 73, .12), (2.75, 68, .14)],
    [(1.0, 66, .14), (2.5, 68, .11)],
]

for bar in range(24):
    start = 4 * bar * BEAT
    index = bar % 4
    pad(start, chords[index], 0.028)
    for offset, note, level in motifs[index]:
        if 16 <= bar < 18 and offset > 2 or bar >= 22 and offset < 1:
            continue
        if 12 <= bar < 16 and offset >= 2.5:
            note += 12
        bell(start + offset * BEAT, note, level, 0.27 * np.sin(bar + offset))
    if 4 <= bar < 23:
        bass(start + .045, roots[index], 1.52, .21)
        bass(start + 2.04 * BEAT, roots[index], 1.32, .18)
        if bar % 4 == 3 and bar < 20:
            bass(start + 3.52 * BEAT, roots[index] + 7, .42, .13)
    if 4 <= bar < 22 and bar not in (16, 17):
        kick(start, .48)
        kick(start + (2.5 if bar % 2 else 2) * BEAT, .40)
        if bar >= 8 and bar % 4 == 2:
            kick(start + 3.5 * BEAT, .25)
        for beat in (1, 3):
            snare(start + beat * BEAT + .016, .27 if bar >= 8 else .17)
        for step in range(8):
            t = time(.20)
            envelope = np.exp(-t * (28 if step == 7 else 55)) * (1 - np.exp(-850 * t))
            swing = .045 if step % 2 else 0
            place(start + (step / 2 + swing) * BEAT, noise(t, 6300, 14500) * envelope * RNG.uniform(.048, .10), (-1) ** step * .35, .10)
    if 8 <= bar < 16 or 18 <= bar < 21:
        for step in (0, 3, 5, 7):
            bell(start + (step / 2 + .025) * BEAT, chords[index][step % 5] + 12, .045, (-1) ** step * .65)

# Alternating filtered reflections leave space around the dry melody.
for number, (delay, gain) in enumerate([(0.11, .22), (0.28, .16), (.75 * BEAT, .40), (1.5 * BEAT, .20), (2.25 * BEAT, .10)]):
    offset = round(delay * RATE)
    reflection = space[:-offset, ::-1] if number % 2 == 0 else space[:-offset]
    mix[offset:] += gain * sosfilt(butter(1, 4100 - 450 * number, fs=RATE, output="sos"), reflection, axis=0)

mix = np.tanh(1.25 * mix)
mix[-RATE * 2:] *= np.linspace(1, 0, RATE * 2)[:, None]
mix *= 0.86 / np.max(np.abs(mix))
output = Path(__file__).resolve().parents[1] / "assets" / "low-orbit.mp3"
output.parent.mkdir(exist_ok=True)
subprocess.run([
    "ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(RATE), "-ac", "2", "-i", "pipe:0",
    "-c:a", "libmp3lame", "-b:a", "192k", "-metadata", "title=Low Orbit", "-metadata", "artist=Mira Vale", str(output),
], input=mix.astype("<f4").tobytes(), check=True)
