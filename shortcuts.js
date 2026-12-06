// Keyboard shortcuts for the player. Skipped while typing, in dialogs, or when a control owns the key.
(() => {
  const audio = document.querySelector("audio");
  if (!audio) return;
  const calm = matchMedia("(prefers-reduced-motion: reduce)");
  const typing = el => el.closest("input, textarea, select, [contenteditable]");
  const activatable = el => el.closest("button, a, summary, [role=button]");

  document.addEventListener("keydown", event => {
    if (event.defaultPrevented || event.ctrlKey || event.metaKey || event.altKey || event.isComposing) return;
    if (document.querySelector("dialog[open]") || typing(event.target)) return;
    const key = event.key.toLowerCase();
    const jump = event.shiftKey ? 10 : 5;
    const seek = offset => {
      if (Number.isFinite(audio.duration)) audio.currentTime = Math.max(0, Math.min(audio.duration, audio.currentTime + offset));
    };
    const volume = step => {
      audio.muted = false;
      audio.volume = Math.max(0, Math.min(1, Math.round((audio.volume + step) * 10) / 10));
    };
    if (key === " " || key === "k") {
      if (activatable(event.target) && key === " ") return; // Space already activates a focused button.
      document.querySelector(".player-play")?.click();
    } else if (key === "arrowleft") seek(-jump);
    else if (key === "arrowright") seek(jump);
    else if (key === "arrowup") volume(0.1);
    else if (key === "arrowdown") volume(-0.1);
    else if (key === "m") document.querySelector("#mute")?.click();
    else if (key === "t") document.querySelector("#theme-button")?.click();
    else if (key === "l") {
      const lyrics = document.querySelector("#lyrics");
      if (!lyrics) return;
      lyrics.scrollIntoView({ behavior: calm.matches ? "auto" : "smooth" });
      (lyrics.querySelector(".is-active") || lyrics.querySelector(".lyric-line"))?.focus({ preventScroll: true });
    } else return;
    event.preventDefault();
  });

  // Show the hint only where a keyboard is likely.
  if (matchMedia("(hover: hover) and (pointer: fine)").matches) {
    const footer = document.querySelector(".site-footer");
    const hint = document.createElement("span");
    hint.className = "shortcut-hint";
    hint.textContent = "Keys: Space play · ← → seek · ↑ ↓ volume · M mute · T theme" + (document.querySelector("#lyrics") ? " · L lyrics" : "");
    footer?.insertBefore(hint, footer.lastElementChild);
  }
})();
