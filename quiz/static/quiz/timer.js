/**
 * Minuteur circulaire des questions.
 *
 * Le bloc `[data-quiz-timer]` porte la durée (`data-duration`), le
 * formulaire `[data-quiz-form]` est soumis automatiquement à la fin.
 */
(function () {
  "use strict";

  const root = document.querySelector("[data-quiz-timer]");
  const form = document.querySelector("[data-quiz-form]");
  if (!root || !form) {
    return;
  }

  const secondsEl = root.querySelector("[data-timer-seconds]");
  const fill = root.querySelector("[data-timer-fill]");
  const submit = form.querySelector("[data-submit]");
  if (!secondsEl || !fill) {
    return;
  }

  const duration = Number(root.dataset.duration) || 0;
  if (duration <= 0) {
    return;
  }
  const radius = Number(fill.getAttribute("r")) || 45;
  const circumference = 2 * Math.PI * radius;
  let remaining = duration;
  let timerId = null;

  fill.style.strokeDasharray = `${circumference}`;
  fill.style.strokeDashoffset = "0";

  const tick = () => {
    secondsEl.textContent = String(remaining);

    const elapsed = (duration - remaining) / duration;
    fill.style.strokeDashoffset = String(circumference * elapsed);

    if (remaining <= 5) {
      root.classList.add("timer-warning");
    }

    if (remaining <= 0) {
      root.classList.add("timer-expired");
      if (submit) {
        submit.disabled = true;
        submit.textContent = "Temps écoulé…";
      }
      window.clearInterval(timerId);
      window.setTimeout(() => form.submit(), 500);
      return;
    }

    remaining -= 1;
  };

  tick();
  timerId = window.setInterval(tick, 1000);
})();
