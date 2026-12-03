/**
 * Duel en ligne : interroge périodiquement l'état partagé et recharge la page
 * quand l'adversaire répond, quand la question change ou quand la partie finit.
 * Sans JavaScript, une balise <noscript> recharge déjà la page toutes les 3 s.
 */
(function () {
  "use strict";

  const root = document.querySelector("[data-online-duel]");
  if (!root) {
    return;
  }

  const stateUrl = root.dataset.stateUrl;
  if (!stateUrl) {
    return;
  }

  const signatureOf = (state) => {
    const result = state.result || {};
    return [
      state.status,
      state.current_index,
      state.answered ? "1" : "0",
      result.host ? result.host.score : "",
      result.guest ? result.guest.score : "",
    ].join("|");
  };

  let currentSignature = "";
  const initial = document.getElementById("online-duel-state");
  if (initial) {
    try {
      currentSignature = signatureOf(JSON.parse(initial.textContent));
    } catch (error) {
      currentSignature = "";
    }
  }

  let inFlight = false;
  let stopped = false;

  const poll = async () => {
    if (inFlight || stopped || document.hidden) {
      return;
    }
    inFlight = true;
    try {
      const response = await fetch(stateUrl, {
        headers: {
          Accept: "application/json",
          "X-Requested-With": "XMLHttpRequest",
        },
        cache: "no-store",
        credentials: "same-origin",
      });
      if (!response.ok) {
        return;
      }
      const state = await response.json();
      const nextSignature = signatureOf(state);
      if (currentSignature && nextSignature !== currentSignature) {
        stopped = true;
        window.location.reload();
        return;
      }
      currentSignature = nextSignature;
    } catch (error) {
      // Réseau momentanément indisponible : le prochain passage réessaiera.
    } finally {
      inFlight = false;
    }
  };

  window.setInterval(poll, 1800);
  document.addEventListener("visibilitychange", () => {
    if (!document.hidden) {
      poll();
    }
  });

  document.querySelectorAll("[data-copy-code]").forEach((button) => {
    button.addEventListener("click", async () => {
      const value = button.dataset.copyValue || "";
      if (!value) {
        return;
      }
      try {
        await navigator.clipboard.writeText(value);
        const previous = button.textContent;
        button.textContent = "Copié !";
        window.setTimeout(() => {
          button.textContent = previous;
        }, 1800);
      } catch (error) {
        // Le presse-papiers peut être indisponible (contexte non sécurisé).
      }
    });
  });
})();
