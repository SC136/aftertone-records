function timeLabel(seconds) {
  const whole = Math.max(0, Math.floor(seconds || 0));
  return Math.floor(whole / 60) + ":" + String(whole % 60).padStart(2, "0");
}

function setIcon(button, icon) {
  button.querySelector("use").setAttribute("href", "#" + icon);
}

function createAudioTransport(audio) {
  const seek = document.querySelector("#seek");
  const elapsed = document.querySelector("#elapsed");
  const duration = document.querySelector("#duration");
  const mute = document.querySelector("#mute");
  const volumeLevel = document.querySelector("#volume-level");
  const waveProgress = document.querySelector("#wave-progress");

  function syncPosition() {
    if (!Number.isFinite(audio.duration) || !audio.duration) return;
    seek.disabled = false;
    const position = audio.currentTime;
    elapsed.textContent = timeLabel(position);
    duration.textContent = timeLabel(audio.duration);
    seek.max = audio.duration;
    seek.value = position;
    seek.setAttribute("aria-valuetext", timeLabel(position) + " of " + timeLabel(audio.duration));
    waveProgress.setAttribute("width", (100 * position / audio.duration) + "%");
  }

  seek.addEventListener("input", () => {
    if (Number.isFinite(audio.duration)) {
      audio.currentTime = Number(seek.value);
      syncPosition();
    }
  });
  seek.addEventListener("keydown", event => {
    if (!Number.isFinite(audio.duration)) return;
    if (event.key !== "ArrowRight" && event.key !== "ArrowLeft") return;
    event.preventDefault();
    const offset = event.key === "ArrowRight" ? 5 : -5;
    audio.currentTime = Math.max(0, Math.min(audio.duration, audio.currentTime + offset));
    syncPosition();
  });
  let lastAudibleVolume = audio.volume || 1;
  function syncVolume() {
    const silent = audio.muted || audio.volume === 0;
    if (!silent) lastAudibleVolume = audio.volume;
    const percent = silent ? 0 : Math.round(audio.volume * 100);
    volumeLevel.value = percent;
    volumeLevel.style.setProperty("--volume-fill", percent + "%");
    volumeLevel.setAttribute("aria-valuetext", percent + "%");
    setIcon(mute, silent ? "muted" : "volume");
    mute.setAttribute("aria-label", silent ? "Unmute audio" : "Mute audio");
    mute.setAttribute("aria-pressed", String(silent));
  }
  mute.addEventListener("click", () => {
    const silent = audio.muted || audio.volume === 0;
    if (audio.volume === 0) audio.volume = lastAudibleVolume;
    audio.muted = !silent;
  });
  volumeLevel.addEventListener("input", () => {
    audio.volume = volumeLevel.valueAsNumber / 100;
    audio.muted = audio.volume === 0;
    syncVolume();
  });
  // Some mobile browsers reserve volume control for the device buttons.
  const volumeProbe = new Audio();
  try { volumeProbe.volume = 0.5; } catch { /* The volume property is read-only. */ }
  volumeLevel.hidden = volumeProbe.volume !== 0.5;
  audio.addEventListener("volumechange", syncVolume);
  syncVolume();
  function resetPosition(title, length) {
    elapsed.textContent = "0:00";
    duration.textContent = length;
    seek.disabled = true;
    seek.value = 0;
    seek.setAttribute("aria-label", "Seek through " + title);
    seek.setAttribute("aria-valuetext", "0:00 of " + length);
    waveProgress.setAttribute("width", "0%");
  }

  for (const event of ["loadedmetadata", "durationchange", "timeupdate", "seeked"]) {
    audio.addEventListener(event, syncPosition);
  }
  seek.disabled = !Number.isFinite(audio.duration);
  syncPosition();
  audio.controls = false;
  document.querySelector("#transport").hidden = false;
  return { resetPosition };
}
