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
    headless: config.headless ?? false,
    executablePath: config.browser_executable || undefined,
    defaultViewport: config.viewport || { width: 1600, height: 900 },
    args: [
      "--autoplay-policy=no-user-gesture-required",
      "--start-fullscreen",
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
    console.log(`opened ${config.url}`);

    await page.evaluate(() => {
      return new Promise((resolve) => {
        window.addEventListener(
          "course-video-finished",
          (event) => resolve(event.detail || null),
          { once: true },
        );
      });
    });

    console.log("presentation finished");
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
