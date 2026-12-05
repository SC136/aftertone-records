const audio = document.querySelector("#audio");
const playButtons = [...document.querySelectorAll("[data-play]")];
const seek = document.querySelector("#seek");
const elapsed = document.querySelector("#elapsed");
const duration = document.querySelector("#duration");
const mute = document.querySelector("#mute");
const volumeLevel = document.querySelector("#volume-level");
const title = document.querySelector("#release-title").textContent;
const waveProgress = document.querySelector("#wave-progress");
const playerStatus = document.querySelector("#player-status");
const dialog = document.querySelector("#share-dialog");
const shareButton = document.querySelector("#share-button");
const shareTime = document.querySelector("#share-time");
const releaseLink = document.querySelector("#release-link");
const copyStatus = document.querySelector("#copy-status");
let sharePosition = 0;
let shareVersion = 0;

function timeLabel(seconds) {
  const whole = Math.max(0, Math.floor(seconds || 0));
  return Math.floor(whole / 60) + ":" + String(whole % 60).padStart(2, "0");
}

function setIcon(button, icon) {
  button.querySelector("use").setAttribute("href", "#" + icon);
}

function syncPlay() {
  const playing = !audio.paused && !audio.ended;
  for (const button of playButtons) {
    setIcon(button, playing ? "pause" : "play");
    button.setAttribute("aria-label", (playing ? "Pause " : "Play ") + title);
  }
  document.querySelector("#hero-play-label").textContent = playing ? "Pause single" : "Play single";
}

function syncPosition() {
  if (!Number.isFinite(audio.duration) || !audio.duration) return;
  const position = audio.currentTime;
  elapsed.textContent = timeLabel(position);
  duration.textContent = timeLabel(audio.duration);
  seek.max = audio.duration;
  seek.value = position;
  seek.setAttribute("aria-valuetext", timeLabel(position) + " of " + timeLabel(audio.duration));
  waveProgress.setAttribute("width", (100 * position / audio.duration) + "%");
}

async function togglePlayback() {
  if (!audio.paused) {
    audio.pause();
    return;
  }
  try {
    await audio.play();
    playerStatus.textContent = "";
  } catch (error) {
    if (error.name !== "AbortError") playerStatus.textContent = "Playback is unavailable. Use Download track to listen.";
  }
}

for (const button of playButtons) {
  button.addEventListener("click", togglePlayback);
  button.hidden = false;
}
for (const event of ["play", "pause", "ended"]) audio.addEventListener(event, syncPlay);
for (const event of ["durationchange", "timeupdate", "seeked"]) audio.addEventListener(event, syncPosition);
audio.addEventListener("error", () => {
  playerStatus.textContent = "The audio could not load. Use Download track or reload the page.";
});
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
function loadStartTime() {
  const requested = Number(new URL(location.href).searchParams.get("t"));
  if (Number.isFinite(requested) && requested > 0 && requested < audio.duration) audio.currentTime = requested;
  syncPosition();
}
if (audio.readyState >= 1) loadStartTime();
else audio.addEventListener("loadedmetadata", loadStartTime, { once: true });
audio.controls = false;
document.querySelector("#transport").hidden = false;
syncPlay();

function updateShareLink() {
  const url = new URL(location.href);
  url.hash = "";
  url.search = "";
  if (shareTime.checked && sharePosition > 0) url.searchParams.set("t", sharePosition);
  releaseLink.value = url.href;
  copyStatus.textContent = "";
  shareVersion++;
}
shareButton.addEventListener("click", () => {
  sharePosition = Math.floor(audio.currentTime);
  shareTime.checked = false;
  document.querySelector("#share-position").textContent = timeLabel(sharePosition);
  document.querySelector("#start-option").hidden = !sharePosition;
  updateShareLink();
  dialog.showModal();
});
shareTime.addEventListener("change", updateShareLink);
document.querySelector("#close-share").addEventListener("click", () => dialog.close());
dialog.addEventListener("click", event => {
  if (event.target !== dialog) return;
  const rect = dialog.getBoundingClientRect();
  if (event.clientX < rect.left || event.clientX > rect.right || event.clientY < rect.top || event.clientY > rect.bottom) dialog.close();
});
document.querySelector("#copy-link").addEventListener("click", async () => {
  const version = shareVersion;
  try {
    await navigator.clipboard.writeText(releaseLink.value);
    if (version === shareVersion) copyStatus.textContent = "Link copied.";
  } catch {
    if (version !== shareVersion) return;
    releaseLink.select();
    copyStatus.textContent = "Link selected. Use your device’s Copy command.";
  }
});
shareButton.hidden = typeof dialog.showModal !== "function";

const navigation = [...document.querySelectorAll(".site-header nav a")];
function markSection(id) {
  for (const link of navigation) {
    if (link.hash === "#" + id) link.setAttribute("aria-current", "location");
    else link.removeAttribute("aria-current");
  }
}
function syncNavigation() {
  const hash = location.hash.slice(1);
  markSection(navigation.some(link => link.hash === "#" + hash) ? hash : "release");
}
window.addEventListener("hashchange", syncNavigation);
syncNavigation();
