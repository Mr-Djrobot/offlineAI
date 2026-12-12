// Run with Playwright and Edge installed, after building the portal.
const { chromium } = require("playwright");
const { spawn } = require("node:child_process");
const { randomBytes } = require("node:crypto");
const { once } = require("node:events");
const assert = require("node:assert/strict");

async function smoke() {
  const password = randomBytes(20).toString("hex");
  const server = spawn(
    process.env.PYTHON || "python",
    [
      "-u",
      "-c",
      `
import os, socket, uvicorn
from backend import main, db
from sqlalchemy.pool import StaticPool
main.engine = db.sa.create_engine("sqlite://", poolclass=StaticPool,
                                   connect_args={"check_same_thread": False})
db.migrate(main.engine)
db.create_user(main.engine, "demo", "editor", os.environ["DEMO_PASSWORD"])
sock = socket.socket()
sock.bind(("127.0.0.1", 0))
sock.listen()
print(sock.getsockname()[1])
uvicorn.Server(uvicorn.Config(main.app, access_log=False)).run(sockets=[sock])
`,
    ],
    {
      env: {
        ...process.env,
        DATABASE_URL: "sqlite://",
        DEMO_PASSWORD: password,
        AEGIS_AUDIT_KEY: randomBytes(32).toString("hex"),
      },
      stdio: ["ignore", "pipe", "inherit"],
    },
  );
  let browser;
  try {
    const [data] = await Promise.race([
      once(server.stdout, "data"),
      once(server, "exit").then(() => {
        throw Error("Server exited");
      }),
    ]);
    const origin = "http://127.0.0.1:" + Number(data.toString().trim());
    browser = await chromium.launch({ channel: "msedge" });
    const page = await browser.newPage();
    const external = [];
    await page.route("**/*", (route) => {
      if (new URL(route.request().url()).origin === origin)
        return route.continue();
      external.push(route.request().url());
      return route.abort();
    });
    await page.goto(origin);
    await page.getByLabel("Username").fill("demo");
    await page.getByLabel("Password").fill(password);
    await page.getByRole("button", { name: /Sign in/ }).click();
    await page.getByLabel("Project name").fill("Savings");
    await page.getByRole("button", { name: /Create project/ }).click();
    await page.getByText("Savings", { exact: true }).waitFor();
    await page.reload();
    await page.getByText("Savings", { exact: true }).waitFor();
    const click = (name) =>
      page.getByRole("button", { name, exact: true }).first().click();
    await click("Open workspace →");
    await click("Load transfer example");
    await click("Design cases");
    await click("Agent desk");
    await click("Prepare full suite");
    await page.getByText("10 of 10 local checks passed").waitFor();
    if (process.env.SCREEN_DIR) {
      await page.setViewportSize({ width: 1440, height: 1000 });
      await page.screenshot({
        path: process.env.SCREEN_DIR + "/agent.png",
        fullPage: true,
      });
    }
    await click("Test data");
    await page.getByText("Test Customer 1", { exact: true }).waitFor();
    await click("API studio");
    await page.getByText(/POST .+ · Success/).waitFor();
    await click("Security");
    await page.getByText(/signatures verified/).waitFor();
    await click("Pilot checks");
    await page.getByText("Repeatable synthetic data").waitFor();
    await click("Test cases");
    await click("Use old locator for repair demo");
    await page.getByText(/T1 · R1 · Functional · #send/).waitFor();
    await click("Approve");
    await page.getByText("Approved", { exact: true }).waitFor();
    await click("Automation");
    await click("Approve & run locally");
    await page.getByText(/#1 · T1 · Locator missing/).waitFor();
    await page.getByRole("button", { name: /^Repairs/ }).click();
    await click("Approve locator change");
    await click("Approve & run locally");
    await page.getByText(/#2 · T1 · Passed/).waitFor();
    await page.setViewportSize({ width: 390, height: 800 });
    assert(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    );
    await page.getByRole("button", { name: "Sign out" }).click();
    await page.getByLabel("Username").waitFor();
    assert.deepEqual(external, []);
    console.log("Browser smoke passed");
  } finally {
    server.kill();
    await browser?.close();
  }
}
smoke().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
