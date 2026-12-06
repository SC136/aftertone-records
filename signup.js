// Demo signup: shows an animated confirmation. A form with a real endpoint (no data-demo) posts normally.
(() => {
  const form = document.querySelector(".signup-form[data-demo]");
  const toast = document.querySelector("#signup-toast");
  if (!form || !toast) return;
  let timer = 0;
  function hide() {
    clearTimeout(timer);
    toast.classList.remove("is-visible");
    setTimeout(() => { if (!toast.classList.contains("is-visible")) toast.hidden = true; }, 500);
  }
  form.addEventListener("submit", event => {
    event.preventDefault();
    toast.querySelector("small").textContent = form.elements.email.value + " · demo, nothing was sent";
    form.reset();
    clearTimeout(timer);
    toast.hidden = false;
    toast.getBoundingClientRect(); // Commit the hidden state so the entrance animates.
    toast.classList.add("is-visible");
    timer = setTimeout(hide, 5000);
  });
  toast.addEventListener("click", hide);
})();
