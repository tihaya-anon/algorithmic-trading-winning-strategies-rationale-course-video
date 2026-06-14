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
      "--no-sandbox",
      "--disable-setuid-sandbox",
      "--disable-dev-shm-usage",
      "--disable-crash-reporter",
      "--disable-breakpad",
    ],
  });

  try {
    const page = await browser.newPage();
    await page.goto(config.url, { waitUntil: "networkidle0" });
    await page.waitForSelector(".reveal .slides");
    await page.evaluate(() => {
      const reveal = window.Reveal;
      if (!reveal) {
        throw new Error("Reveal runtime missing");
      }
      reveal.configure({
        transition: "none",
        backgroundTransition: "none",
        autoAnimate: false,
      });
      reveal.slide(0, 0);
    });
    await page.waitForFunction(() => {
      const reveal = window.Reveal;
      if (!reveal) {
        return false;
      }
      const current = reveal.getCurrentSlide();
      return !!current && current.id === "title-slide";
    });
    await new Promise((resolve) => setTimeout(resolve, 300));

    const clip = await page.evaluate(() => {
      const viewport = document.querySelector(".reveal .slides");
      if (!viewport) {
        throw new Error("Reveal viewport missing");
      }
      const rect = viewport.getBoundingClientRect();
      return {
        x: Math.max(0, rect.x),
        y: Math.max(0, rect.y),
        width: Math.max(1, rect.width),
        height: Math.max(1, rect.height),
      };
    });

    await page.screenshot({
      path: config.output_path,
      type: "png",
      clip,
    });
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
