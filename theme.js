// Runs in <head> before first paint so the saved or system theme never flashes.
(() => {
  const root = document.documentElement;
  const dark = matchMedia("(prefers-color-scheme: dark)");
  let saved = null;
  try { saved = localStorage.getItem("theme"); } catch {}
  const current = () => (saved === "light" || saved === "dark" ? saved : dark.matches ? "dark" : "light");
  function apply() {
    const theme = current();
    root.dataset.theme = theme;
    document.querySelector('meta[name="theme-color"]')?.setAttribute("content", theme === "dark" ? "#161711" : "#f8f7f2");
    const button = document.querySelector("#theme-button");
    if (button) button.setAttribute("aria-label", theme === "dark" ? "Switch to light theme" : "Switch to dark theme");
  }
  apply();
  dark.addEventListener("change", apply);
  addEventListener("DOMContentLoaded", () => {
    apply();
    document.querySelector("#theme-button")?.addEventListener("click", event => {
      saved = current() === "dark" ? "light" : "dark";
      try { localStorage.setItem("theme", saved); } catch {}
      const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
      if (calm) return apply();
      if (!document.startViewTransition) {
        // Browsers without View Transitions get a short colour fade instead.
        root.classList.add("theme-fade");
        apply();
        setTimeout(() => root.classList.remove("theme-fade"), 450);
        return;
      }
      // The new theme grows as a circle from the button.
      const box = event.currentTarget.getBoundingClientRect();
      const x = box.left + box.width / 2, y = box.top + box.height / 2;
      const radius = Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y));
      // A transition that never gets a frame (throttled tab) must not leave the old theme in place.
      setTimeout(apply, 1000);
      document.startViewTransition(apply).ready.then(() => root.animate(
        { clipPath: [`circle(0 at ${x}px ${y}px)`, `circle(${radius}px at ${x}px ${y}px)`] },
        { duration: 550, easing: "ease-in-out", pseudoElement: "::view-transition-new(root)" }
      ));
    });
  });
})();
