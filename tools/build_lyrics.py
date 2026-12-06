"""Render demo lyrics with per-syllable timing. Lines are placed on the track's beat grid."""

from html import escape


def render_lyrics(lyrics):
    if not lyrics:
        return ""
    beat = 60 / lyrics["bpm"]
    offset = lyrics.get("offset", 0)
    items = []
    previous_end = 0
    for line in lyrics["lines"]:
        start = offset + line["beat"] * beat
        end = start + line["beats"] * beat
        if start < previous_end:
            raise ValueError(f'Lyric line overlaps the previous one: {line["text"]}')
        previous_end = end
        if line.get("rest"):  # An instrumental marker: highlighted as a whole, no syllables.
            items.append(f'<li class="lyric-line is-rest" data-start="{start:.2f}" data-end="{end:.2f}">{escape(line["text"])}</li>')
            continue
        words = [word.split("-") for word in line["text"].split()]
        weights = [1 + len(syllable) for word in words for syllable in word]
        total, clock, markup = sum(weights), start, []
        weights = iter(weights)
        for word in words:
            parts = []
            for syllable in word:
                span = (end - start) * next(weights) / total
                parts.append(f'<span class="syl" data-s="{clock:.2f}" data-e="{clock + span:.2f}">{escape(syllable)}</span>')
                clock += span
            markup.append(f'<span class="word">{"".join(parts)}</span>')
        items.append(f'<li class="lyric-line" data-start="{start:.2f}" data-end="{end:.2f}">{" ".join(markup)}</li>')
    return (
        '<section class="lyrics" id="lyrics" aria-labelledby="lyrics-title">'
        '<div class="lyrics-intro"><h2 id="lyrics-title">Lyrics <span class="demo-tag">Demo</span></h2>'
        f'<p>{escape(lyrics["note"])}</p></div>'
        f'<ol class="lyrics-list" id="lyrics-list" aria-label="Demo lyrics. Select a line to jump to it.">{"".join(items)}</ol></section>'
    )
