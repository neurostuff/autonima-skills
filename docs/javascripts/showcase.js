/* Auto-advancing crossfade showcase for the Synthesizer homepage.
 * Respects prefers-reduced-motion, pauses on hover/focus, and supports manual tab selection.
 * Compatible with Zensical instant navigation (document$.subscribe or DOMContentLoaded).
 */
(function () {
  const INTERVAL_MS = 4800;

  function initShowcase(root) {
    if (!root || root.dataset.synInit === "1") return;
    root.dataset.synInit = "1";

    const slides = Array.from(root.querySelectorAll(".syn-slide"));
    const tabs = Array.from(root.querySelectorAll(".syn-tab"));
    if (!slides.length || slides.length !== tabs.length) return;

    const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let index = 0;
    let timer = null;
    let paused = false;

    function show(next, restartProgress) {
      index = ((next % slides.length) + slides.length) % slides.length;
      slides.forEach((s, i) => {
        const active = i === index;
        s.classList.toggle("is-active", active);
        s.setAttribute("aria-hidden", active ? "false" : "true");
      });
      tabs.forEach((t, i) => {
        const active = i === index;
        t.classList.toggle("is-active", active);
        t.setAttribute("aria-selected", active ? "true" : "false");
        const bar = t.querySelector(".syn-tab-bar");
        if (bar && restartProgress) {
          bar.style.animation = "none";
          void bar.offsetWidth;
          bar.style.animation = "";
        }
      });
    }

    function stop() {
      if (timer !== null) {
        clearInterval(timer);
        timer = null;
      }
      root.classList.add("is-paused");
    }

    function start() {
      if (reduceMotion || paused) return;
      stop();
      root.classList.remove("is-paused");
      timer = setInterval(() => show(index + 1, true), INTERVAL_MS);
    }

    tabs.forEach((tab, i) => {
      tab.addEventListener("click", () => {
        show(i, true);
        if (!paused) start();
      });
    });

    root.addEventListener("mouseenter", () => {
      paused = true;
      stop();
    });
    root.addEventListener("mouseleave", () => {
      paused = false;
      start();
    });
    root.addEventListener("focusin", () => {
      paused = true;
      stop();
    });
    root.addEventListener("focusout", (e) => {
      if (!root.contains(e.relatedTarget)) {
        paused = false;
        start();
      }
    });

    show(0, true);
    if (!reduceMotion) start();
  }

  function boot() {
    document.querySelectorAll(".syn-showcase").forEach(initShowcase);
  }

  if (typeof document$ !== "undefined" && document$.subscribe) {
    document$.subscribe(boot);
  } else if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();
