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
    page.on("console", (msg) => {
      console.log(`[browser:${msg.type()}] ${msg.text()}`);
    });
    page.on("pageerror", (err) => {
      console.error(`[pageerror] ${err.message}`);
    });

    await page.goto(config.url, { waitUntil: "networkidle0" });
    await page.waitForSelector(".reveal .slides");
    await page.emulateMediaType("screen");
    console.log(`opened ${config.url}`);

    await page.pdf({
      path: config.output_pdf,
      printBackground: true,
      preferCSSPageSize: true,
    });
    console.log(`exported pdf ${config.output_pdf}`);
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
