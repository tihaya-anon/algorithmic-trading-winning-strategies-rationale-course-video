const fs = require("fs");
const path = require("path");

async function main() {
  const configPath = process.argv[2];
  if (!configPath) {
    throw new Error("expected config path");
  }

  const config = JSON.parse(fs.readFileSync(configPath, "utf8"));
  const puppeteer = loadPuppeteer(config.puppeteer_module_path);

  const browser = await puppeteer.launch({
    headless: config.headless ?? true,
    executablePath: config.browser_executable || undefined,
    defaultViewport: config.viewport || { width: 1600, height: 900 },
    args: [
      "--autoplay-policy=no-user-gesture-required",
      "--no-first-run",
      "--disable-session-crashed-bubble",
    ],
  });

  try {
    const page = await browser.newPage();
    page.on("console", (msg) => {
      console.log(`[browser:${msg.type()}] ${msg.text()}`);
    });
    page.on("pageerror", (err) => {
      console.error(`[pageerror] ${err.message}`);
    });

    await page.goto(config.url, { waitUntil: "networkidle0" });
    await page.waitForSelector(".reveal .slides");
    await page.evaluate(() => {
      const reveal = window.Reveal;
      if (!reveal) {
        throw new Error("Reveal runtime missing");
      }

      const style = document.createElement("style");
      style.setAttribute("data-course-video-recording", "true");
      style.textContent = `
        .reveal .slides section,
        .reveal .slides section * {
          transition: none !important;
          animation: none !important;
        }
      `;
      document.head.appendChild(style);

      reveal.configure({
        transition: "none",
        backgroundTransition: "none",
        autoAnimate: false,
      });
      reveal.slide(0, 0);
    });
    await waitForStableSlide(page);
    console.log(`opened ${config.url}`);

    const slides = await page.evaluate(() => {
      const reveal = window.Reveal;
      if (!reveal) {
        throw new Error("Reveal runtime missing");
      }
      const titleSlide = document.getElementById("title-slide");
      const contentSlides = Array.from(document.querySelectorAll(".reveal .slides section.slide.level2"));
      const orderedSlides = titleSlide ? [titleSlide, ...contentSlides] : contentSlides;
      return orderedSlides.map((slide, index) => {
        const indices = reveal.getIndices(slide);
        return {
          index,
          id: slide.id || null,
          h: Number(indices.h ?? 0),
          v: Number(indices.v ?? 0),
          f: Number(indices.f ?? 0),
        };
      });
    });
    console.log(`slides ${slides.length}`);

    for (const slide of slides) {
      await page.evaluate((target) => {
        window.Reveal.slide(target.h, target.v, target.f);
      }, slide);
      await page.waitForFunction(
        (target) => {
          const reveal = window.Reveal;
          if (!reveal) {
            return false;
          }
          const current = reveal.getCurrentSlide();
          if (!current) {
            return false;
          }
          return (current.id || null) === target.id;
        },
        {},
        slide,
      );
      await waitForStableSlide(page);
      const clip = await getRevealViewportClip(page);
      await page.screenshot({
        path: path.join(config.frames_dir, `slide-${String(slide.index).padStart(3, "0")}.png`),
        type: "png",
        clip,
      });
      console.log(`captured slide ${slide.index}: ${slide.id}`);
    }
  } finally {
    await browser.close();
  }
}

async function waitForStableSlide(page) {
  await page.waitForFunction(() => {
    const reveal = window.Reveal;
    if (!reveal) {
      return false;
    }
    const current = reveal.getCurrentSlide();
    if (!current) {
      return false;
    }
    if (document.querySelector(".reveal .slides .present[data-transition]")) {
      return false;
    }
    if (document.querySelector(".reveal .slides .present .fragment.visible:not(.current-fragment)")) {
      return false;
    }

    const images = Array.from(current.querySelectorAll("img"));
    for (const image of images) {
      const source = image.getAttribute("src") || image.getAttribute("data-src");
      if (!source) {
        continue;
      }
      if (!image.complete || image.naturalWidth === 0 || image.naturalHeight === 0) {
        return false;
      }
      const rect = image.getBoundingClientRect();
      if (rect.width === 0 || rect.height === 0) {
        return false;
      }
    }

    const svgs = Array.from(current.querySelectorAll("svg"));
    for (const svg of svgs) {
      const rect = svg.getBoundingClientRect();
      if (rect.width === 0 || rect.height === 0) {
        return false;
      }
    }

    return true;
  });
  await new Promise((resolve) => setTimeout(resolve, 300));
}

async function getRevealViewportClip(page) {
  const clip = await page.evaluate(() => {
    const reveal = window.Reveal;
    if (!reveal) {
      throw new Error("Reveal runtime missing");
    }

    const viewport = document.querySelector(".reveal .slides");
    if (!viewport) {
      throw new Error("Reveal viewport missing");
    }

    const rect = viewport.getBoundingClientRect();
    return {
      x: rect.x,
      y: rect.y,
      width: rect.width,
      height: rect.height,
      scale: window.devicePixelRatio || 1,
    };
  });

  return {
    x: Math.max(0, clip.x),
    y: Math.max(0, clip.y),
    width: Math.max(1, clip.width),
    height: Math.max(1, clip.height),
  };
}

function loadPuppeteer(modulePath) {
  if (modulePath) {
    return require(path.resolve(modulePath));
  }
  return require("puppeteer");
}

main().catch((error) => {
  console.error(error && error.stack ? error.stack : String(error));
  process.exit(1);
});
