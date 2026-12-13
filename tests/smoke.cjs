// Run with Playwright and Edge installed, after building the portal.
const { chromium } = require("playwright");
const { spawn } = require("node:child_process");
const { randomBytes } = require("node:crypto");
const { once } = require("node:events");
const assert = require("node:assert/strict");

async function smoke() {
  const password = randomBytes(20).toString("hex");
  const fs = require("node:fs"),
    path = require("node:path");
  const scratch = fs.mkdtempSync(
    path.join(require("node:os").tmpdir(), "aegis-smoke-"),
  );
  const server = spawn(
    process.env.PYTHON || "python",
    [
      "-u",
      "-c",
      `
import os, socket, uvicorn
from backend import main, db
main.engine = db.database()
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
        DATABASE_URL:
          "sqlite:///" + path.join(scratch, "smoke.db").replaceAll("\\\\", "/"),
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
    page.on("pageerror", (e) => console.error(e.message));
    page.on("response", async (r) => {
      if (r.status() >= 400 && r.url().includes("pipelines"))
        console.error(await r.text());
    });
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
    const click = (name) => (
      console.log(name),
      page.getByRole("button", { name, exact: true }).first().click()
    );
    await click("Open workspace →");
    await page.locator(".tile").first().waitFor();
    if (process.env.SCREEN_DIR)
      await page.screenshot({ path: process.env.SCREEN_DIR + "/workflow.png" });
    await click("Requirements");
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
    await click("Workflows");
    await page.getByRole("button", { name: "Validate", exact: true }).waitFor();
    if (process.env.SCREEN_DIR)
      await page.screenshot({ path: process.env.SCREEN_DIR + "/workflow.png" });
    await click("Validate");
    await page.getByText(/8 steps checked/).waitFor();
    page.once("dialog", (d) => d.accept());
    await page
      .getByLabel("Workflow library")
      .selectOption({ label: "All agents · Banking assurance" });
    await click("List");
    await page.locator(".builder .panel button").nth(15).waitFor();
    await click("Canvas");
    await click("Validate");
    await page.getByText(/16 steps checked/).waitFor();
    await click("Publish");
    await click("Run");
    await page
      .getByLabel("Review comment")
      .fill("Reviewed local transfer assertion");
    await click("Approve and continue");
    await page.locator(".feed:has-text('running') img").waitFor();
    if (process.env.SCREEN_DIR)
      await page.screenshot({ path: process.env.SCREEN_DIR + "/running.png" });
    await page
      .locator("h3")
      .getByText("Succeeded", { exact: true })
      .or(page.locator("h3").filter({ hasText: "Succeeded" }))
      .first()
      .waitFor();
    await page.getByText(/Release recommendation · Hold/).waitFor();
    await click("API studio");
    await click("Save mapping");
    await click("Start mock");
    await click("Send request");
    await page
      .getByText(/HTTP 200/)
      .first()
      .waitFor();
    await click("Stop mock");
    await click("Test data");
    await page.getByLabel("Product").selectOption("KYC");
    await click("Generate batch");
    await page.getByText(/KYC · Seed/).waitFor();
    await click("Approve batch for export");
    await page
      .getByText(/Approved v1/)
      .first()
      .waitFor();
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
    if (server.exitCode === null) {
      const done = once(server, "exit");
      server.kill();
      await done;
    }
    fs.rmSync(scratch, { recursive: true, force: true });
    await browser?.close();
  }
}
smoke().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
