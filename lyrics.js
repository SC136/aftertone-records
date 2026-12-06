// Highlights the current lyric line and fills each syllable as the audio passes it.
(() => {
  const audio = document.querySelector("#audio");
  const list = document.querySelector("#lyrics-list");
  if (!audio || !list) return;
  const lines = [...list.querySelectorAll(".lyric-line")].map(element => ({
    element, start: +element.dataset.start, end: +element.dataset.end,
    syllables: [...element.querySelectorAll(".syl")].map(el => ({ el, s: +el.dataset.s, e: +el.dataset.e })),
  }));
  const calm = matchMedia("(prefers-reduced-motion: reduce)");
  let active = -1, shown = "", frame = 0;

  function paint() {
    const now = audio.currentTime;
    const reached = lines.findLastIndex(line => now >= line.start);
    const current = reached >= 0 && now <= lines[reached].end + 0.4 ? reached : -1;
    const passed = reached; // lines up to here have started; between lines none is active
    // Past lines depend on position too, so a seek into a gap must refresh them.
    const state = current + ":" + passed;
    if (state !== shown) {
      lines.forEach((line, i) => {
        line.element.classList.toggle("is-active", i === current);
        line.element.classList.toggle("is-past", i <= passed && i !== current);
        if (i !== current) for (const { el } of line.syllables) el.style.removeProperty("--p");
      });
      if (current >= 0 && current !== active) {
        const { element } = lines[current];
        list.scrollTo({ top: element.offsetTop - (list.clientHeight - element.offsetHeight) / 2, behavior: calm.matches ? "auto" : "smooth" });
      }
      active = current;
      shown = state;
    }
    if (current >= 0) {
      for (const { el, s, e } of lines[current].syllables) {
        el.style.setProperty("--p", Math.min(1, Math.max(0, (now - s) / (e - s))).toFixed(3));
      }
    }
  }
  function loop() {
    paint();
    frame = audio.paused ? 0 : requestAnimationFrame(loop);
  }
  audio.addEventListener("play", () => { if (!frame) frame = requestAnimationFrame(loop); });
  for (const type of ["pause", "seeked", "timeupdate", "loadedmetadata"]) audio.addEventListener(type, () => { if (audio.paused) paint(); });

  function seekTo(line) {
    audio.currentTime = line.start;
    paint();
  }
  for (const line of lines) {
    const { element } = line;
    element.tabIndex = 0;
    element.setAttribute("role", "button");
    element.addEventListener("click", () => seekTo(line));
    element.addEventListener("keydown", event => {
      if (event.key !== "Enter" && event.key !== " ") return;
      event.preventDefault();
      seekTo(line);
    });
  }
  paint();
})();
