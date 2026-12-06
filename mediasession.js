// Lock-screen, headphone and media-key controls through the Media Session API.
(() => {
  const audio = document.querySelector("audio");
  if (!audio || !("mediaSession" in navigator)) return;
  const session = navigator.mediaSession;
  const rows = [...document.querySelectorAll(".catalogue-row")];

  function describe() {
    const title = document.querySelector(".player .track-title")?.textContent;
    const artist = document.querySelector(".player .track-artist")?.textContent;
    const cover = document.querySelector(".player .thumbnail")?.src;
    session.metadata = new MediaMetadata({
      title, artist, album: "Aftertone Records", artwork: cover ? [{ src: cover }] : [],
    });
  }
  const handlers = {
    play: () => audio.play(),
    pause: () => audio.pause(),
    seekbackward: d => { audio.currentTime = Math.max(0, audio.currentTime - (d.seekOffset || 10)); },
    seekforward: d => { audio.currentTime = Math.min(audio.duration, audio.currentTime + (d.seekOffset || 10)); },
    seekto: d => { audio.currentTime = d.seekTime; },
  };
  if (rows.length) {
    // On the catalogue the queue follows the list. The row's own button owns track switching.
    const step = offset => {
      const here = rows.findIndex(row => audio.src.endsWith(decodeURI(row.dataset.audio)));
      rows[here + offset]?.querySelector(".row-play")?.click();
    };
    handlers.previoustrack = () => step(-1);
    handlers.nexttrack = () => step(1);
  }
  for (const [action, handler] of Object.entries(handlers)) {
    try { session.setActionHandler(action, handler); } catch { /* Action unsupported here. */ }
  }

  let lastReport = 0;
  function position() {
    if (!Number.isFinite(audio.duration) || audio.currentTime > audio.duration) return;
    const now = Date.now();
    if (now - lastReport < 1000 && audio.readyState > 1 && !audio.paused) return;
    lastReport = now;
    session.setPositionState({ duration: audio.duration, position: audio.currentTime, playbackRate: audio.playbackRate });
  }
  const state = () => { session.playbackState = audio.paused ? "paused" : "playing"; };
  audio.addEventListener("play", () => { describe(); state(); });
  audio.addEventListener("pause", state);
  for (const type of ["loadedmetadata", "durationchange", "seeked", "timeupdate", "ratechange"]) audio.addEventListener(type, position);
  describe();
})();
