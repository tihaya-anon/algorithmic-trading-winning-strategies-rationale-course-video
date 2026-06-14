from __future__ import annotations

from shared.config import PRESENTATION_RUNTIME_NAME


def runtime_filename() -> str:
    return PRESENTATION_RUNTIME_NAME


def runtime_source() -> str:
    return """const runtimeScript = document.currentScript;
const runtimeParams = new URLSearchParams(window.location.search);
const recordingMode = runtimeParams.has("record");

window.addEventListener("DOMContentLoaded", () => {
  if (recordingMode) {
    return;
  }

  const reveal = window.Reveal;
  const debugConsole = createDebugConsole();
  log("runtime boot");
  if (!reveal) {
    log("Reveal missing");
    return;
  }

  if (!runtimeScript) {
    log("runtime script tag missing");
    return;
  }

  const manifestUrl = runtimeScript.dataset.manifest;
  if (!manifestUrl) {
    log("manifest URL missing");
    return;
  }
  const manifestBaseUrl = new URL(manifestUrl, window.location.href);
  log(`manifest URL: ${manifestBaseUrl.href}`);
  let slideManifest = [];
  let contentSlides = [];
  let currentAudio = null;
  let currentSlideIndex = -1;
  let preloadedAudio = null;
  let preloadedAudioUrl = null;

  const dispatchFinished = () => {
    log("presentation finished");
    window.dispatchEvent(new CustomEvent("course-video-finished", {
      detail: { slideIndex: currentSlideIndex, slideCount: slideManifest.length }
    }));
  };

  const stopAudio = () => {
    if (!currentAudio) return;
    log("stop audio");
    currentAudio.pause();
    currentAudio.currentTime = 0;
    currentAudio = null;
  };

  const resolveAudioUrl = (entry) => {
    return new URL(entry.audio, manifestBaseUrl).href;
  };

  const preloadSlideAudio = (slideIndex) => {
    const entry = slideManifest.find((item) => Number(item.index) === slideIndex + 1);
    if (!entry || !entry.audio) {
      return;
    }
    const audioUrl = resolveAudioUrl(entry);
    if (preloadedAudioUrl === audioUrl) {
      return;
    }
    preloadedAudioUrl = audioUrl;
    preloadedAudio = new Audio(audioUrl);
    preloadedAudio.preload = "auto";
    preloadedAudio.load();
    log(`preload slide ${slideIndex + 1}: ${audioUrl}`);
  };

  const playSlideAudio = (slideIndex) => {
    stopAudio();
    currentSlideIndex = slideIndex;
    if (slideIndex < 0) {
      log("current slide has no narration");
      preloadSlideAudio(0);
      return;
    }
    const entry = slideManifest.find((item) => Number(item.index) === slideIndex + 1);
    if (!entry || !entry.audio) {
      log(`missing audio entry for slide ${slideIndex + 1}`);
      return;
    }

    const audioUrl = resolveAudioUrl(entry);
    log(`play slide ${slideIndex + 1}: ${audioUrl}`);
    if (preloadedAudio && preloadedAudioUrl === audioUrl) {
      currentAudio = preloadedAudio;
      preloadedAudio = null;
      preloadedAudioUrl = null;
      currentAudio.currentTime = 0;
      log("use preloaded audio");
    } else {
      currentAudio = new Audio(audioUrl);
    }
    currentAudio.preload = "auto";
    currentAudio.addEventListener("loadedmetadata", () => {
      log(`audio metadata loaded: ${Math.round(currentAudio.duration * 1000)}ms`);
    }, { once: true });
    currentAudio.addEventListener("canplaythrough", () => {
      log("audio canplaythrough");
    }, { once: true });
    currentAudio.addEventListener("error", () => {
      const mediaError = currentAudio.error;
      log(`audio error: ${mediaError ? mediaError.code : "unknown"}`);
    });
    currentAudio.addEventListener("ended", () => {
      log(`audio ended for slide ${slideIndex + 1}`);
      if (slideIndex === slideManifest.length - 1) {
        dispatchFinished();
      }
    }, { once: true });
    currentAudio.play().catch((error) => {
      log(`audio play failed: ${error && error.message ? error.message : error}`);
      console.warn("slide audio playback failed", error);
    });
    preloadSlideAudio(slideIndex + 1);
  };

  const findContentSlideIndex = (slideElement) => {
    return contentSlides.findIndex((item) => item === slideElement);
  };

  const syncCurrentSlide = (slideElement) => {
    const currentSlide = slideElement || reveal.getCurrentSlide();
    const slideIndex = findContentSlideIndex(currentSlide);
    log(`sync slide ${slideIndex}`);
    playSlideAudio(slideIndex);
  };

  fetch(manifestUrl)
    .then((response) => {
      if (!response.ok) throw new Error(`manifest fetch failed: ${response.status}`);
      return response.json();
    })
    .then((manifest) => {
      slideManifest = Array.isArray(manifest.slides) ? manifest.slides : [];
      contentSlides = Array.from(document.querySelectorAll(".reveal .slides section.slide.level2"));
      const titleSlide = document.getElementById("title-slide");
      if (titleSlide && slideManifest.length > contentSlides.length) {
        contentSlides = [titleSlide, ...contentSlides];
      }
      configureTitleSlideHold(slideManifest);
      log(`manifest loaded: ${slideManifest.length} slides`);
      log(`content slides found: ${contentSlides.length}`);
      reveal.on("slidechanged", (event) => syncCurrentSlide(event.currentSlide));
      reveal.on("overviewshown", stopAudio);
      reveal.on("paused", stopAudio);
      syncCurrentSlide();
    })
    .catch((error) => {
      log(`runtime init failed: ${error && error.message ? error.message : error}`);
      console.warn("slide audio runtime could not initialize", error);
    });

  function createDebugConsole() {
    const panel = document.createElement("div");
    panel.id = "course-video-debug";
    panel.style.position = "fixed";
    panel.style.right = "16px";
    panel.style.bottom = "16px";
    panel.style.zIndex = "99999";
    panel.style.width = "420px";
    panel.style.maxWidth = "calc(100vw - 32px)";
    panel.style.maxHeight = "32vh";
    panel.style.overflow = "auto";
    panel.style.padding = "10px 12px";
    panel.style.borderRadius = "10px";
    panel.style.background = "rgba(20, 24, 34, 0.88)";
    panel.style.color = "#f8fafc";
    panel.style.font = "12px/1.4 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace";
    panel.style.boxShadow = "0 12px 32px rgba(0, 0, 0, 0.3)";
    panel.style.whiteSpace = "pre-wrap";
    panel.style.wordBreak = "break-word";
    panel.innerHTML = "<strong>course-video debug</strong>";
    document.body.appendChild(panel);
    return panel;
  }

  function log(message) {
    console.log("[course-video]", message);
    const line = document.createElement("div");
    line.textContent = `${new Date().toLocaleTimeString()} ${message}`;
    debugConsole.appendChild(line);
    while (debugConsole.childElementCount > 18) {
      debugConsole.removeChild(debugConsole.children[1]);
    }
    debugConsole.scrollTop = debugConsole.scrollHeight;
  }

  function configureTitleSlideHold(slideManifest) {
    const titleSlide = document.getElementById("title-slide");
    if (!titleSlide) {
      log("title slide missing");
      return;
    }
    const titleEntry = Array.isArray(slideManifest)
      ? slideManifest.find((item) => Number(item.index) === 1 && item.slide_id === "title-slide")
      : null;
    const holdMs = titleEntry && Number.isFinite(Number(titleEntry.autoslide_ms))
      ? Number(titleEntry.autoslide_ms)
      : 2500;
    titleSlide.setAttribute("data-autoslide", String(holdMs));
    log(`title slide hold: ${holdMs}ms`);
  }
});
"""
