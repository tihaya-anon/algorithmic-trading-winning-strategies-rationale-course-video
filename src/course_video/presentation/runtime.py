from __future__ import annotations

from course_video.constants import PRESENTATION_RUNTIME_NAME


def runtime_filename() -> str:
    return PRESENTATION_RUNTIME_NAME


def runtime_source() -> str:
    return """window.addEventListener("DOMContentLoaded", () => {
  const reveal = window.Reveal;
  if (!reveal) return;

  const runtimeScript = document.currentScript;
  if (!runtimeScript) return;

  const manifestUrl = runtimeScript.dataset.manifest;
  if (!manifestUrl) return;

  let slideManifest = [];
  let currentAudio = null;

  const stopAudio = () => {
    if (!currentAudio) return;
    currentAudio.pause();
    currentAudio.currentTime = 0;
    currentAudio = null;
  };

  const playSlideAudio = (slideIndex) => {
    stopAudio();
    const entry = slideManifest.find((item) => Number(item.index) === slideIndex + 1);
    if (!entry || !entry.audio) return;

    currentAudio = new Audio(entry.audio);
    currentAudio.preload = "auto";
    currentAudio.play().catch((error) => {
      console.warn("slide audio playback failed", error);
    });
  };

  const syncCurrentSlide = () => {
    const indices = reveal.getIndices();
    playSlideAudio(indices.h ?? 0);
  };

  fetch(manifestUrl)
    .then((response) => {
      if (!response.ok) throw new Error(`manifest fetch failed: ${response.status}`);
      return response.json();
    })
    .then((manifest) => {
      slideManifest = Array.isArray(manifest.slides) ? manifest.slides : [];
      reveal.on("slidechanged", syncCurrentSlide);
      reveal.on("overviewshown", stopAudio);
      reveal.on("paused", stopAudio);
      syncCurrentSlide();
    })
    .catch((error) => {
      console.warn("slide audio runtime could not initialize", error);
    });
});
"""
