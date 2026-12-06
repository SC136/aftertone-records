const audio = document.querySelector("#audio");
const playButtons = [...document.querySelectorAll("[data-play]")];
const title = document.querySelector("#release-title").textContent;
const playerStatus = document.querySelector("#player-status");
const dialog = document.querySelector("#share-dialog");
const shareButton = document.querySelector("#share-button");
const shareTime = document.querySelector("#share-time");
const releaseLink = document.querySelector("#release-link");
const copyStatus = document.querySelector("#copy-status");
const nativeShare = document.querySelector("#native-share");
const qrFigure = document.querySelector("#qr-figure");
const qrCode = document.querySelector("#qr-code");
let sharePosition = 0;
let shareVersion = 0;

function syncPlay() {
  const playing = !audio.paused && !audio.ended;
  for (const button of playButtons) {
    setIcon(button, playing ? "pause" : "play");
    button.setAttribute("aria-label", (playing ? "Pause " : "Play ") + title);
  }
  document.querySelector("#hero-play-label").textContent = playing ? "Pause single" : "Play single";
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
audio.addEventListener("error", () => {
  playerStatus.textContent = "The audio could not load. Use Download track or reload the page.";
});
createAudioTransport(audio);
function loadStartTime() {
  const requested = Number(new URL(location.href).searchParams.get("t"));
  if (Number.isFinite(requested) && requested > 0 && requested < audio.duration) audio.currentTime = requested;
}
if (audio.readyState >= 1) loadStartTime();
else audio.addEventListener("loadedmetadata", loadStartTime, { once: true });
syncPlay();

function updateShareLink() {
  const url = new URL(location.href);
  url.hash = "";
  url.search = "";
  if (shareTime.checked && sharePosition > 0) url.searchParams.set("t", sharePosition);
  releaseLink.value = url.href;
  qrCode.innerHTML = qrSvg(url.href);
  qrFigure.hidden = !qrCode.firstChild;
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
nativeShare.hidden = typeof navigator.share !== "function";
nativeShare.addEventListener("click", async () => {
  try {
    await navigator.share({ title: `${title} · Aftertone Records`, url: releaseLink.value });
  } catch (error) {
    if (error.name !== "AbortError") copyStatus.textContent = "Sharing is unavailable. Copy the link instead.";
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
