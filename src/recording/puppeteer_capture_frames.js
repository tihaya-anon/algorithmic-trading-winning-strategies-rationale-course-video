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
    console.log(`opened ${config.url}`);

    const slideCount = await page.evaluate(() => {
      return document.querySelectorAll(".reveal .slides section.slide.level2").length;
    });
    console.log(`slides ${slideCount}`);

    await page.screenshot({
      path: path.join(config.frames_dir, "slide-000.png"),
      type: "png",
    });
    console.log("captured slide 0");

    for (let index = 0; index < slideCount; index += 1) {
      await page.evaluate((slideIndex) => {
        window.Reveal.slide(slideIndex + 1, 0);
      }, index);
      await page.waitForFunction(
        (slideIndex) => {
          const current = window.Reveal.getCurrentSlide();
          const slides = Array.from(document.querySelectorAll(".reveal .slides section.slide.level2"));
          return slides.indexOf(current) === slideIndex;
        },
        {},
        index,
      );
      await page.screenshot({
        path: path.join(config.frames_dir, `slide-${String(index + 1).padStart(3, "0")}.png`),
        type: "png",
      });
      console.log(`captured slide ${index + 1}`);
    }
  } finally {
    await browser.close();
  }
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
