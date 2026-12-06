"""Synthesize Tidal Lock from nothing but code: no samples, no downloads.

Built sample by sample with numpy and scipy. ffmpeg measures loudness (EBU R128)
and encodes the MP3. "Tidal Lock" by Juniper Static is a slow synthwave
instrumental in D minor, about 90 seconds, written to assets/tidal-lock.mp3.

Run from the project root:   python tools/render_tidal_lock.py
Needs numpy, scipy, soundfile and ffmpeg on PATH. All randomness is seeded,
so every run writes the same audio.
"""
import json
import re
import subprocess
from functools import cache
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal
from scipy.ndimage import minimum_filter1d, uniform_filter1d

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build"
SONG_DIR = ROOT / "assets"
SEED = 1120

TAU = 2 * np.pi
MIN_RAMP = 0.005  # s: the shortest fade in or out of any sound, so nothing clicks


# --------------------------------------------------------------------------
# Toolkit: pitch, envelopes, oscillators, filters, effects, mastering
# --------------------------------------------------------------------------

NOTE_STEPS = {"C": 0, "C#": 1, "D": 2, "Eb": 3, "E": 4, "F": 5,
              "F#": 6, "G": 7, "Ab": 8, "A": 9, "Bb": 10, "B": 11}


def hz(note):
    """Equal-tempered frequency of a note name such as 'D4' or 'Bb1' (A4 = 440 Hz)."""
    midi = NOTE_STEPS[note[:-1]] + 12 * (int(note[-1]) + 1)
    return 440.0 * 2 ** ((midi - 69) / 12)


def smoothstep(x):
    """S-curve from 0 to 1 with flat ends. Every fade uses it, so none of them click."""
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


def envelope(n, sr, attack=MIN_RAMP, release=MIN_RAMP, decay=None):
    """Amplitude of one sound, n samples long: fade in, optional exponential decay
    (time constant in seconds), and a fade out that lands exactly on zero."""
    t = np.arange(n) / sr
    env = smoothstep(t / max(attack, MIN_RAMP)) * smoothstep(t[::-1] / max(release, MIN_RAMP))
    return env * np.exp(-t / decay) if decay else env


def automation(points, n, sr, log=False):
    """One value per sample through (seconds, value) breakpoints, held at the ends.
    log=True travels in octaves, which is how a filter sweep should move."""
    times, values = zip(*points)
    t = np.arange(n) / sr
    if log:
        return 2 ** np.interp(t, times, np.log2(values))
    return np.interp(t, times, values)


def polyblep(t, dt):
    """Polynomial correction around the jump at phase 0. Rounding the jump off
    over one sample each side removes most of the aliasing of a naive waveform."""
    out = np.zeros_like(t)
    after = t < dt
    x = t[after] / dt[after]
    out[after] = 2 * x - x * x - 1
    before = t > 1 - dt
    x = (t[before] - 1) / dt[before]
    out[before] = x * x + 2 * x + 1
    return out


def cycles(freq, n, sr, start=0.0):
    """Oscillator phase in cycles (wrapped to 0..1) and its per-sample step, for a
    constant frequency or one value per sample."""
    dt = np.broadcast_to(np.asarray(freq, float) / sr, (n,))
    return (start + np.cumsum(dt)) % 1.0, dt


def saw(freq, n, sr, start=0.0):
    """Band-limited sawtooth (PolyBLEP)."""
    t, dt = cycles(freq, n, sr, start)
    return 2 * t - 1 - polyblep(t, dt)


def square(freq, n, sr, start=0.0):
    """Band-limited square wave (PolyBLEP on both edges)."""
    t, dt = cycles(freq, n, sr, start)
    return np.where(t < 0.5, 1.0, -1.0) + polyblep(t, dt) - polyblep((t + 0.5) % 1, dt)


def triangle(freq, n, sr):
    """Round, alias-free triangle from its first three odd harmonics."""
    p = TAU * freq * np.arange(n) / sr
    return np.sin(p) - np.sin(3 * p) / 9 + np.sin(5 * p) / 25


def ensemble(note, n, sr, rng, voices=5, cents=12.0, width=0.8, vibrato=0.0):
    """One note played by several detuned saws fanned across the stereo field.
    `vibrato` (cents) gives each voice its own slow wobble, like a string section."""
    t = np.arange(n) / sr
    out = np.zeros((2, n))
    for spread in np.linspace(-1, 1, voices):
        offset = spread * cents
        if vibrato:
            offset = offset + vibrato * np.sin(TAU * rng.uniform(4.5, 5.5) * t + rng.uniform(0, TAU))
        out += pan(saw(hz(note) * 2 ** (offset / 1200), n, sr, rng.random()), spread * width)
    return out / voices


def butter(x, sr, freq, kind="lowpass", order=2):
    """Static Butterworth filter along the time (last) axis."""
    return signal.sosfilt(signal.butter(order, freq, kind, fs=sr, output="sos"), x, axis=-1)


def biquad(kind, freq, q, sr):
    """RBJ-cookbook low-pass or band-pass as one second-order section."""
    w = TAU * min(freq, 0.45 * sr) / sr
    alpha, c = np.sin(w) / (2 * q), np.cos(w)
    b = [(1 - c) / 2, 1 - c, (1 - c) / 2] if kind == "lowpass" else [alpha, 0.0, -alpha]
    a = [1 + alpha, -2 * c, 1 - alpha]
    return np.array([b + a]) / a[0]


def sweep(x, sr, freq, kind="lowpass", q=0.707, block=256):
    """Filter whose frequency follows a per-sample curve. The coefficients step
    every 256 samples (6 ms) and the filter state carries across, so it glides."""
    y = np.empty_like(x)
    zi = np.zeros((1, *x.shape[:-1], 2))
    for i in range(0, x.shape[-1], block):
        y[..., i:i + block], zi = signal.sosfilt(
            biquad(kind, freq[i], q, sr), x[..., i:i + block], axis=-1, zi=zi)
    return y


def pan(mono, position):
    """Equal-power pan of a mono signal: -1 hard left, 0 centre, +1 hard right."""
    angle = (position + 1) * np.pi / 4
    return np.stack([np.cos(angle) * mono, np.sin(angle) * mono])


def place(track, sound, at, sr, gain=1.0):
    """Mix `sound` into `track` (same channel layout) starting at `at` seconds."""
    i = int(round(at * sr))
    n = min(sound.shape[-1], track.shape[-1] - i)
    track[..., i:i + n] += gain * sound[..., :n]


def noise_riser(n, sr, rng, low, high):
    """Stereo noise through a band-pass sweeping from `low` to `high` Hz, swelling up."""
    freq = low * (high / low) ** (np.arange(n) / n)
    return sweep(rng.standard_normal((2, n)), sr, freq, "bandpass", q=1.5) * envelope(
        n, sr, attack=n / sr, release=0.03)


def reverb_ir(seconds, sr, rng, predelay=0.02):
    """Synthetic room: independent noise per channel (a wide, decorrelated tail)
    under an exponential decay that is 60 dB down at `seconds`. Highs die three
    times faster than lows, as they do in air and soft rooms."""
    n = int(seconds * sr)
    t = np.arange(n) / sr
    noise = rng.standard_normal((2, n))
    decay = np.exp(-np.log(1000) * t / seconds)
    ir = butter(noise, sr, 3000, order=1) * decay + butter(noise, sr, 3000, "highpass", order=1) * decay ** 3
    ir = np.pad(ir * smoothstep(t / 0.01), ((0, 0), (int(predelay * sr), 0)))
    return ir / np.sqrt(np.sum(ir ** 2, axis=-1, keepdims=True))


def reverb(x, ir):
    """Convolve each channel with its own channel of the impulse response."""
    return signal.fftconvolve(x, ir, axes=-1)[..., :x.shape[-1]]


def ping_pong(mono, sr, delay, feedback=0.45, repeats=8, tone=3000.0):
    """Echoes that bounce left, right, left..., each quieter and darker than the last."""
    d = int(round(delay * sr))
    out = np.zeros((2, mono.shape[-1]))
    echo = mono
    for k in range(1, min(repeats, (mono.shape[-1] - 1) // d) + 1):
        echo = feedback * butter(echo, sr, tone, order=1)
        out[(k + 1) % 2, k * d:] += echo[:mono.shape[-1] - k * d]
    return out


def duck(n, sr, hits, depth, recover=0.15):
    """Sidechain-style gain: dips by `depth` on every kick and recovers exponentially."""
    t = np.arange(int(8 * recover * sr)) / sr
    shape = smoothstep(t / MIN_RAMP) * np.exp(-t / recover)
    dip = np.zeros(n)
    for at in hits:
        i = int(round(at * sr))
        m = min(len(shape), n - i)
        dip[i:i + m] = np.maximum(dip[i:i + m], shape[:m])
    return 1 - depth * dip


def compress(x, sr, threshold_db, ratio, detect=0.03, smooth=0.1):
    """Gentle stereo-linked RMS compressor: slow and soft, for bus glue."""
    power = butter(np.mean(x ** 2, axis=0), sr, 1 / (TAU * detect), order=1)
    over = np.maximum(10 * np.log10(np.maximum(power, 1e-12)) - threshold_db, 0)
    gain_db = butter(-over * (1 - 1 / ratio), sr, 1 / (TAU * smooth), order=1)
    return x * 10 ** (gain_db / 20)


def high_shelf(x, sr, freq, gain_db):
    """First-order high shelf (a first-order low-pass and high-pass sum to exactly 1)."""
    return x + (10 ** (gain_db / 20) - 1) * butter(x, sr, freq, "highpass", order=1)


def limit(x, sr, ceiling_db, attack=0.004, hold=0.025):
    """Look-ahead brick-wall limiter on true peaks (4x oversampled). Each needed gain
    dip is widened by `hold` on both sides, then smoothed over `attack`; the
    smoothing never reaches past the widened dip, so no peak gets through."""
    peak = np.max([np.abs(signal.resample_poly(ch, 4, 1)).reshape(-1, 4).max(axis=1) for ch in x], axis=0)
    need = np.minimum(1.0, 10 ** (ceiling_db / 20) / np.maximum(peak, 1e-9))
    gain = minimum_filter1d(need, 2 * int(hold * sr) + 1)
    return x * uniform_filter1d(gain, 2 * int(attack * sr) + 1)


def measure(path):
    """Integrated loudness (LUFS) and true peak (dBTP) from ffmpeg's EBU R128 meter."""
    log = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", str(path),
         "-af", "ebur128=peak=true:framelog=verbose", "-f", "null", "-"],
        capture_output=True, text=True, check=True).stderr
    lufs = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", log)[-1])
    peak = float(re.findall(r"Peak:\s+(-?[\d.]+) dBFS", log)[-1])
    return lufs, peak


def master(mix, sr, target_lufs, ceiling_db, scratch):
    """Gain to the target loudness, limit true peaks to the ceiling, re-measure and
    repeat until within 0.05 LU. Writes `scratch` (float WAV) and returns the audio."""
    sf.write(scratch, mix.T, sr, subtype="FLOAT")
    gain_db = target_lufs - measure(scratch)[0]
    for _ in range(5):
        out = limit(mix * 10 ** (gain_db / 20), sr, ceiling_db)
        sf.write(scratch, out.T, sr, subtype="FLOAT")
        lufs = measure(scratch)[0]
        if abs(lufs - target_lufs) < 0.05:
            break
        gain_db += target_lufs - lufs
    return out


# --------------------------------------------------------------------------
# "Tidal Lock": D minor, 90 BPM, 4/4, the loop Dm Bb F C one bar per chord
# --------------------------------------------------------------------------

SONG_SR = 44_100
BEAT = 60 / 90          # s
BAR = 4 * BEAT          # 2.667 s

# First bar of each section. The brief's sections (intro 4, A 8, fill 1, B 8,
# outro 4) add up to only 67 s, so B plays twice (B2 lifts the lead) to land at ~90 s.
INTRO, A, FILL, B, B2, OUTRO, END = 0, 4, 12, 13, 21, 29, 33
TAIL = 2.5              # s after the last bar for the reverb and echoes to die out

CHORD_LOOP = ["Dm", "Bb", "F", "C"]
PAD_VOICING = {"Dm": ["D3", "A3", "D4", "F4"], "Bb": ["Bb2", "F3", "D4", "F4"],
               "F": ["F3", "A3", "C4", "F4"], "C": ["C3", "G3", "C4", "E4"]}
BASS_ROOT = {"Dm": "D2", "Bb": "Bb1", "F": "F2", "C": "C2"}
ARP_TONES = {"Dm": ["D4", "A4", "D5", "F5"], "Bb": ["Bb3", "F4", "Bb4", "D5"],
             "F": ["F4", "C5", "F5", "A5"], "C": ["C4", "G4", "C5", "E5"]}

PAD_ATTACK, PAD_RELEASE = 0.35, 1.0       # s; neighbouring chords cross-fade
PAD_CUTOFF = [(INTRO, 200), (A, 1800), (FILL, 1800), (B, 3000),   # (bar, Hz): opens in the intro,
              (OUTRO, 3600), (END, 250)]                           # lifts into B, closes at the end
PAD_LEVEL = [(INTRO, 1.0), (OUTRO + 1, 1.0), (END, 0.0)]          # (bar, gain): the outro fade

# Lead phrases as (beat, length in beats, note), four bars each. Long notes,
# all from D minor pentatonic (D F G A C): a call that hangs on G, an answer
# that comes home to D, and a higher call for B2.
CALL = [(0, 2.5, "D5"), (2.5, 0.5, "C5"), (3, 1, "A4"),    # Dm
        (4, 3, "D5"), (7, 1, "F5"),                        # Bb
        (8, 2, "A5"), (10, 1, "G5"), (11, 1, "F5"),        # F
        (12, 3.5, "G5")]                                   # C, left hanging
ANSWER = CALL[:5] + [(8, 1.5, "G5"), (9.5, 0.5, "F5"), (10, 2, "D5"),
                     (12, 2, "C5"), (14, 1.5, "D5")]
CALL_HIGH = CALL[:5] + [(8, 2, "C6"), (10, 1, "A5"), (11, 1, "G5"), (12, 3.5, "G5")]
ECHO = [(0, 2.5, "D5"), (2.5, 0.5, "C5"), (3, 4, "A4"), (8, 5, "D5")]
LEAD_PART = [(B, CALL, 1.0), (B + 4, ANSWER, 1.0), (B2, CALL_HIGH, 1.2),   # (bar, phrase, velocity):
             (B2 + 4, ANSWER, 1.2), (OUTRO, ECHO, 0.55)]                    # B2 lifts the lead ~1.6 dB
GLIDE = 0.035                             # s: portamento time constant
VIBRATO_HZ, VIBRATO_CENTS = 5.0, 18.0
VIBRATO_DELAY, VIBRATO_FADE = 0.3, 0.4    # s after each note starts


def chord_at(bar):
    """Dm Bb F C, one bar each. The fill bar holds the C, so B starts on Dm."""
    if bar == FILL:
        return "C"
    return CHORD_LOOP[(bar - (bar > FILL)) % 4]


def bars(points):
    """Breakpoints given in bars -> seconds."""
    return [(bar * BAR, value) for bar, value in points]


def kick(sr, rng):
    """A sine that drops from 150 Hz to 46 Hz, with a short band-passed noise click."""
    n = int(0.55 * sr)
    t = np.arange(n) / sr
    body = np.sin(TAU * np.cumsum(46 + 104 * np.exp(-t / 0.035)) / sr)
    click = butter(rng.standard_normal(n), sr, (1500, 6000), "bandpass")
    x = body * envelope(n, sr, decay=0.25, release=0.05) + 0.3 * click * envelope(n, sr, decay=0.008)
    return np.tanh(1.5 * x) / np.tanh(1.5)


def snare(sr, rng):
    """Clap-snare: three fast noise bursts and a noise tail (a clap), over a 185 Hz tone."""
    n = int(0.6 * sr)
    burst = np.zeros(n)
    for delay in (0.0, 0.011, 0.022):     # a clap is several hands, a few ms apart
        place(burst, envelope(n, sr, decay=0.007), delay, sr)
    place(burst, 0.5 * envelope(n, sr, decay=0.15), 0.022, sr)
    noise = butter(rng.standard_normal(n), sr, (900, 7500), "bandpass")
    tone = np.sin(TAU * 185 * np.arange(n) / sr) * envelope(n, sr, decay=0.06)
    x = (noise * burst + 0.5 * tone) * envelope(n, sr, release=0.05)   # the tail must end at zero
    return x / np.abs(x).max()


def hat(sr, rng, decay):
    """High-passed noise with a short decay: closed hat at 30 ms, open at 120 ms."""
    n = int(8 * decay * sr)
    return butter(rng.standard_normal(n), sr, 7000, "highpass", order=4) * envelope(n, sr, decay=decay)


def crash(sr, rng):
    """Wide stereo wash of high noise with a long decay."""
    n = int(3 * sr)
    return butter(rng.standard_normal((2, n)), sr, 3500, "highpass") * envelope(n, sr, decay=0.7)


@cache
def pluck(note):
    """Plucked note built additively: a saw's harmonics, the higher ones dying faster."""
    sr, f = SONG_SR, hz(note)
    n = int(0.5 * sr)
    t = np.arange(n) / sr
    x = sum(np.sin(TAU * k * f * t) / k * np.exp(-t * (5 + 3 * k)) for k in range(1, int(10_000 / f) + 1))
    return x * envelope(n, sr, release=0.05)


def gate(notes, n, sr, attack=0.03, release=0.15):
    """Mono-synth loudness: each note's envelope, overlapping ones merged by max,
    so legato notes glide into each other without a new attack."""
    amp = np.zeros(n)
    for start, length, _, velocity in notes:
        i = int(start * sr)
        env = velocity * envelope(int((length + release) * sr), sr, attack, release)
        m = min(len(env), n - i)
        amp[i:i + m] = np.maximum(amp[i:i + m], env[:m])
    return amp


def song_pad(n, sr, rng):
    """Detuned saw pad, five voices per note, through a gentle swept low-pass."""
    out = np.zeros((2, n))
    m = int((BAR + PAD_RELEASE) * sr)
    for bar in range(END):
        for note in PAD_VOICING[chord_at(bar)]:
            place(out, ensemble(note, m, sr, rng) * envelope(m, sr, PAD_ATTACK, PAD_RELEASE), bar * BAR, sr)
    t = np.arange(n) / sr
    cutoff = automation(bars(PAD_CUTOFF), n, sr, log=True) * (1 + 0.1 * np.sin(TAU * t / (4 * BAR)))
    out = butter(sweep(out, sr, cutoff, q=0.8), sr, 100, "highpass")
    return out * automation(bars(PAD_LEVEL), n, sr)


def song_bass(n, sr):
    """Sub bass: the chord root in eighth notes through A, B and B2 (silent in the fill)."""
    out = np.zeros(n)
    m = int(0.85 * BEAT / 2 * sr)
    for bar in range(A, OUTRO):
        if bar != FILL:
            note = triangle(hz(BASS_ROOT[chord_at(bar)]), m, sr) * envelope(m, sr, release=0.03, decay=0.5)
            for eighth in range(8):
                place(out, note, bar * BAR + eighth * BEAT / 2, sr)
    return out


def song_drums(n, sr, rng):
    """The drum machine. Returns the stereo drums, their reverb send, and the kick
    times (which drive the sidechain ducking)."""
    k, s, closed, opened, cym = kick(sr, rng), snare(sr, rng), hat(sr, rng, 0.03), hat(sr, rng, 0.12), crash(sr, rng)
    dry, send, kicks = np.zeros((2, n)), np.zeros((2, n)), []

    def hit(sound, at, gain, position=0.0, verb=0.0):
        stereo = pan(sound, position) if sound.ndim == 1 else sound
        place(dry, stereo, at, sr, gain)
        place(send, stereo, at, sr, gain * verb)
        if sound is k:
            kicks.append(at)

    for bar in range(A, OUTRO):
        t0 = bar * BAR
        if bar == FILL:   # one kick, then a snare roll that speeds up and swells into B
            hit(k, t0, 0.9)
            roll = [1, 2, 2.5, 3, 3.25, 3.5, 3.75]
            for i, beat in enumerate(roll):
                hit(s, t0 + beat * BEAT, 0.15 + 0.4 * i / (len(roll) - 1), verb=0.4)
            place(dry, noise_riser(int(BAR * sr), sr, rng, 300, 9000), t0, sr, 0.12)
            continue
        for beat in [0, 2] + ([2.5] if bar % 2 else []):
            hit(k, t0 + beat * BEAT, 0.9)
        for beat in (1, 3):
            hit(s, t0 + beat * BEAT, 0.55, verb=0.45)
        if bar < A + 4:   # A starts thin (kick, snare, bass); the hats join halfway
            continue
        for eighth in range(8):   # off-beats a touch louder; open hats lift B2
            sound = opened if bar >= B2 and eighth in (3, 7) else closed
            gain = 0.12 * (1.0 if eighth % 2 else 0.7) * rng.uniform(0.85, 1.0)
            hit(sound, t0 + eighth * BEAT / 2 + rng.normal(0, 0.003), gain, position=0.3, verb=0.1)
    for bar in (A, B, B2, OUTRO):
        hit(cym, bar * BAR, 0.18, verb=0.4)
    hit(k, OUTRO * BAR, 0.9)   # last downbeat; the outro has no beat
    return dry, send, kicks


def song_lead(n, sr):
    """Mono lead: a soft square/saw blend with slight portamento and delayed vibrato.
    In B2 a quiet sine an octave up doubles it."""
    notes = [(bar * BAR + beat * BEAT, beats * BEAT, hz(name), velocity)
             for bar, phrase, velocity in LEAD_PART for beat, beats, name in phrase]
    starts = np.array([note[0] for note in notes])
    t = np.arange(n) / sr
    current = np.maximum(np.searchsorted(starts, t, side="right") - 1, 0)
    target = np.log2([note[2] for note in notes])[current]
    a = np.exp(-1 / (GLIDE * sr))   # one-pole glide in octaves = portamento
    octaves, _ = signal.lfilter([1 - a], [1, -a], target, zi=[a * target[0]])
    depth = VIBRATO_CENTS / 1200 * smoothstep((t - starts[current] - VIBRATO_DELAY) / VIBRATO_FADE)
    freq = 2 ** (octaves + depth * np.sin(TAU * VIBRATO_HZ * t))
    tone = butter(0.6 * square(freq, n, sr) + 0.4 * saw(freq, n, sr), sr, 2400)
    b2 = [note for note in notes if B2 * BAR <= note[0] < OUTRO * BAR]
    octave_up = np.sin(TAU * np.cumsum(2 * freq) / sr) * gate(b2, n, sr)
    return tone * gate(notes, n, sr) + 0.15 * octave_up


def song_arp(n, sr):
    """Quiet 16th-note pluck arpeggio through B and B2, alternating left and right."""
    out = np.zeros((2, n))
    for bar in range(B, OUTRO):
        tones = ARP_TONES[chord_at(bar)]
        for step in range(16):
            velocity = (1.0 if step % 4 == 0 else 0.7) * (1.2 if bar >= B2 else 1.0)
            place(out, pan(pluck(tones[step % 4]), 0.35 if step % 2 else -0.35),
                  bar * BAR + step * BEAT / 4, sr, velocity)
    return out


def song_layers(n, sr, rng):
    """Every part of the song as stereo audio, with its mix level and reverb send."""
    drums, drum_send, kicks = song_drums(n, sr, rng)
    lead = song_lead(n, sr)
    arp = song_arp(n, sr) * duck(n, sr, kicks, 0.3)
    return {   # name: (audio, level, reverb send)
        "drums": (drums, 1.0, 0.0),
        "drum reverb": (drum_send, 0.0, 1.0),   # per-hit sends: lots of snare, no kick
        "pad": (song_pad(n, sr, rng) * duck(n, sr, kicks, 0.3), 0.36, 0.3),
        "bass": (pan(song_bass(n, sr) * duck(n, sr, kicks, 0.75), 0), 0.6, 0.0),
        "lead": (pan(lead, 0), 0.6, 0.35),
        "arp": (arp, 0.3, 0.5),
        "echoes": (ping_pong(lead + 0.6 * arp.sum(axis=0), sr, 0.75 * BEAT), 0.4, 0.4),   # dotted eighths
    }


def mix_layers(layers, sr, ir, wet):
    """Sum the layers dry, plus their reverb sends through one shared room."""
    dry = sum(level * audio for audio, level, _ in layers.values())
    send = sum(verb * audio for audio, _, verb in layers.values())
    return dry + wet * reverb(butter(send, sr, 200, "highpass"), ir)   # no reverb on the lows: keeps them tight


def make_song():
    """Render, mix and master Tidal Lock; encode it as a tagged 192 kbps MP3."""
    sr = SONG_SR
    n = int((END * BAR + TAIL) * sr)
    rng = np.random.default_rng(SEED)
    mix = mix_layers(song_layers(n, sr, rng), sr, reverb_ir(2.5, sr, rng), wet=0.3)
    mix *= automation([(n / sr - 1.5, 1.0), (n / sr, 0.0)], n, sr)   # make sure it ends on silence
    mix = compress(mix / np.abs(mix).max(), sr, threshold_db=-20, ratio=2.0)
    mix = high_shelf(mix, sr, 7000, -2.0)

    BUILD.mkdir(parents=True, exist_ok=True)
    wav, mp3 = BUILD / "tidal-lock-master.wav", SONG_DIR / "tidal-lock.mp3"
    meta = json.loads((ROOT / "tidal-lock.json").read_text(encoding="utf-8"))
    # Targets are checked on the MP3 itself: LAME's quantizer rounds down and takes
    # ~0.3 dB off at 192 kbps, and decoded true peaks can overshoot the WAV's.
    target, ceiling = -14.0, -1.5
    for _ in range(4):
        master(mix, sr, target, ceiling, wav)
        subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(wav),
                        "-c:a", "libmp3lame", "-b:a", "192k", "-id3v2_version", "3",
                        "-metadata", f"title={meta['title']}", "-metadata", f"artist={meta['artist']}",
                        "-metadata", f"genre={meta['genre']}", "-metadata", f"date={meta['released'][:4]}",
                        str(mp3)], check=True)
        lufs, peak = measure(mp3)
        if abs(lufs + 14) <= 0.1 and peak <= -1.0:
            break
        target -= lufs + 14
        ceiling -= max(peak + 1.05, 0.0)
    assert abs(lufs + 14) <= 0.1 and peak <= -1.0, (lufs, peak)
    print(f"{mp3.relative_to(ROOT)}: {n / sr:.1f} s, {lufs:.1f} LUFS, {peak:.1f} dBTP")


if __name__ == "__main__":
    make_song()
