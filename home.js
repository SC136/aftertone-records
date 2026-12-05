// The original Low Orbit release lived at the label root. Preserve shared moments and deep links.
const oldSections = ["#release", "#liner-notes", "#credits", "#streaming-title", "#player-panel", "#press-heading"];
if (new URLSearchParams(location.search).has("t") || oldSections.includes(location.hash)) {
  location.replace("releases/low-orbit/" + location.search + location.hash);
} else {
  initCatalogue();
}

function initCatalogue() {
  const rows = [...document.querySelectorAll(".catalogue-row")];
  const audio = document.querySelector("#catalogue-audio");
  const buttons = [...document.querySelectorAll("[data-track]")];
  const caption = document.querySelector("#playing-record");
  const message = document.querySelector("#play-message");
  let current = 0;

  function sync() {
    for (const button of buttons) {
      const index = Number(button.dataset.track);
      const playing = index === current && !audio.paused && !audio.ended;
      const label = (playing ? "Pause " : "Play ") + rows[index].dataset.title;
      button.setAttribute("aria-label", label);
      button.setAttribute("aria-pressed", String(playing));
      button.querySelector("use").setAttribute("href", playing ? "#home-pause" : "#home-play");
      const text = button.querySelector("span");
      if (text) text.textContent = label;
    }
  }

  async function play(index) {
    if (index !== current) {
      current = index;
      const track = rows[index].dataset;
      audio.src = track.audio;
      caption.textContent = track.title + " · " + track.artist;
    }
    message.textContent = "";
    try {
      await audio.play();
    } catch (error) {
      if (error.name !== "AbortError") message.textContent = "Playback is unavailable. Open the release to download the track.";
    }
    sync();
  }

  for (const button of buttons) {
    button.hidden = false;
    button.addEventListener("click", () => {
      const index = Number(button.dataset.track);
      if (current === index && !audio.paused) audio.pause();
      else play(index);
    });
  }
  audio.addEventListener("ended", () => {
    if (current + 1 < rows.length) play(current + 1);
    else sync();
  });
  audio.addEventListener("error", () => {
    message.textContent = "The audio could not load. Open the release to download the track.";
  });
  audio.addEventListener("play", sync);
  audio.addEventListener("pause", sync);
  sync();
}
