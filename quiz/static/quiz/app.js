/**
 * Interactions de l'interface : menu mobile, apparitions au défilement,
 * messages fermables et affichage des mots de passe.
 */
(function () {
  "use strict";

  const header = document.querySelector("[data-header]");
  const nav = document.querySelector("[data-nav]");
  const navToggle = document.querySelector("[data-nav-toggle]");

  const closeNav = () => {
    if (!nav || !navToggle) {
      return;
    }
    nav.classList.remove("is-open");
    navToggle.setAttribute("aria-expanded", "false");
  };

  if (navToggle && nav) {
    navToggle.addEventListener("click", () => {
      const isOpen = nav.classList.toggle("is-open");
      navToggle.setAttribute("aria-expanded", String(isOpen));
    });

    nav.querySelectorAll("a").forEach((link) => {
      link.addEventListener("click", closeNav);
    });

    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape") {
        closeNav();
      }
    });
  }

  const updateHeader = () => {
    if (!header) {
      return;
    }
    header.classList.toggle("is-scrolled", window.scrollY > 8);
  };

  updateHeader();
  window.addEventListener("scroll", updateHeader, { passive: true });

  const reduceMotion =
    window.matchMedia &&
    window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  const animateCount = (element) => {
    const target = Number(element.dataset.countTo);
    if (!Number.isFinite(target)) {
      return;
    }
    if (reduceMotion || target === 0) {
      element.textContent = String(target);
      return;
    }
    const duration = 700;
    const start = window.performance.now();
    const tick = (now) => {
      const progress = Math.min((now - start) / duration, 1);
      const eased = 1 - Math.pow(1 - progress, 3);
      element.textContent = String(Math.round(target * eased));
      if (progress < 1) {
        window.requestAnimationFrame(tick);
      }
    };
    window.requestAnimationFrame(tick);
  };

  const activateCharts = (root) => {
    root.querySelectorAll("[data-count-to]").forEach(animateCount);
    root.querySelectorAll(".bar-fill").forEach((bar) => {
      const finalWidth = bar.style.width;
      if (!finalWidth) {
        return;
      }
      if (reduceMotion) {
        return;
      }
      bar.style.width = "0%";
      window.requestAnimationFrame(() => {
        window.requestAnimationFrame(() => {
          bar.style.width = finalWidth;
        });
      });
    });
  };

  if (!reduceMotion) {
    document.querySelectorAll("[data-count-to]").forEach((element) => {
      element.textContent = "0";
    });
  }

  const reveals = document.querySelectorAll(".reveal");
  if (reveals.length && "IntersectionObserver" in window) {
    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-visible");
            activateCharts(entry.target);
            observer.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.12, rootMargin: "0px 0px -40px 0px" }
    );
    reveals.forEach((element) => observer.observe(element));
  } else {
    reveals.forEach((element) => {
      element.classList.add("is-visible");
      activateCharts(element);
    });
  }

  document.querySelectorAll("[data-message]").forEach((message) => {
    const close = message.querySelector("[data-message-close]");
    const remove = () => {
      message.style.opacity = "0";
      message.style.transform = "translateY(-6px)";
      window.setTimeout(() => message.remove(), 220);
    };
    if (close) {
      close.addEventListener("click", remove);
    }
    window.setTimeout(remove, 7000);
  });

  const soloTheme = document.querySelector("#id_solo_theme");
  if (soloTheme) {
    document.querySelectorAll("[data-theme-pick]").forEach((button) => {
      button.addEventListener("click", () => {
        const value = button.dataset.themePick;
        const option = Array.from(soloTheme.options).find(
          (item) => item.value === value
        );
        if (!option) {
          return;
        }
        soloTheme.value = value;
        const card = soloTheme.closest("details");
        if (card) {
          card.open = true;
          card.classList.add("is-flash");
          window.setTimeout(() => card.classList.remove("is-flash"), 1200);
        }
        (card || soloTheme).scrollIntoView({
          behavior: reduceMotion ? "auto" : "smooth",
          block: "center",
        });
        window.setTimeout(
          () => soloTheme.focus({ preventScroll: true }),
          reduceMotion ? 0 : 350
        );
      });
    });
  }

  const demo = document.querySelector("[data-demo-quiz]");
  if (demo) {
    const questions = Array.from(demo.querySelectorAll("[data-demo-question]"));
    const dots = Array.from(demo.querySelectorAll(".demo-dot"));
    const progress = demo.querySelector("[data-demo-progress]");
    const scoreLabel = demo.querySelector("[data-demo-score]");
    const next = demo.querySelector("[data-demo-next]");
    const total = questions.length;
    let current = 0;
    let score = 0;
    let answered = false;

    const updateScore = () => {
      scoreLabel.textContent = `Score : ${score} / ${total}`;
    };

    const showQuestion = () => {
      answered = false;
      questions.forEach((question, index) => {
        question.hidden = index !== current;
      });
      dots.forEach((dot, index) => {
        dot.classList.toggle("is-current", index === current);
        dot.classList.toggle("is-done", index < current);
      });
      progress.textContent = `Question ${current + 1} sur ${total}`;
      next.disabled = true;
      next.textContent =
        current === total - 1 ? "Recommencer" : "Question suivante";
    };

    questions.forEach((question) => {
      const options = Array.from(question.querySelectorAll("[data-demo-option]"));
      const feedback = question.querySelector("[data-demo-feedback]");
      const verdict = question.querySelector("[data-demo-verdict]");
      const correct = Number(question.dataset.correct);

      options.forEach((option, index) => {
        option.addEventListener("click", () => {
          if (answered) {
            return;
          }
          answered = true;
          const isRight = index === correct;
          options.forEach((other, otherIndex) => {
            other.disabled = true;
            if (otherIndex === correct) {
              other.classList.add("is-correct");
            }
          });
          if (!isRight) {
            option.classList.add("is-wrong");
          }
          feedback.classList.toggle("is-wrong", !isRight);
          verdict.textContent = isRight
            ? "Bonne réponse !"
            : `Presque ! La bonne réponse était : ${options[correct]
                .querySelector("span:last-child")
                .textContent.trim()}`;
          feedback.hidden = false;
          if (isRight) {
            score += 1;
          }
          updateScore();
          next.disabled = false;
          next.focus({ preventScroll: true });
        });
      });
    });

    next.addEventListener("click", () => {
      if (current === total - 1) {
        score = 0;
        questions.forEach((question) => {
          question.querySelectorAll("[data-demo-option]").forEach((option) => {
            option.disabled = false;
            option.classList.remove("is-correct", "is-wrong");
          });
          question.querySelector("[data-demo-feedback]").hidden = true;
        });
        current = 0;
        updateScore();
        showQuestion();
        return;
      }
      current += 1;
      showQuestion();
    });

    updateScore();
    showQuestion();
  }

  document.querySelectorAll("[data-password-toggle]").forEach((button) => {
    button.addEventListener("click", () => {
      const wrapper = button.closest(".password-field");
      const input = wrapper ? wrapper.querySelector("input") : null;
      if (!input) {
        return;
      }
      const show = input.type === "password";
      input.type = show ? "text" : "password";
      button.textContent = show ? "Masquer" : "Afficher";
      button.setAttribute(
        "aria-label",
        show ? "Masquer le mot de passe" : "Afficher le mot de passe"
      );
    });
  });

})();
