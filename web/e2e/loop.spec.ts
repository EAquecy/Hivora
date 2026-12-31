import { execFileSync } from "node:child_process";
import fs from "node:fs";
import http from "node:http";
import path from "node:path";
import { expect, test, type Browser, type Page } from "@playwright/test";

const tmp = path.join(__dirname, ".tmp");
const shots = path.join(tmp, "shots");
const backend = path.join(__dirname, "../../backend");
const python = process.env.PYTHON ?? path.join(backend, ".venv/bin/python");
const PASSWORD = "a-long-test-phrase-91";

/** A picture drawn in the browser, different for each label. */
async function picture(page: Page, label: string, colour: string) {
  const data = await page.evaluate(([text, fill]) => {
    const canvas = Object.assign(document.createElement("canvas"), { width: 960, height: 540 });
    const ctx = canvas.getContext("2d")!;
    ctx.fillStyle = fill;
    ctx.fillRect(0, 0, 960, 540);
    ctx.fillStyle = "#fff";
    ctx.font = "bold 72px sans-serif";
    ctx.fillText(text, 60, 290);
    return canvas.toDataURL("image/png").split(",")[1];
  }, [label, colour]);
  return { name: `${label}.png`, mimeType: "image/png", buffer: Buffer.from(data, "base64") };
}

function latestLink(email: string) {
  const folder = path.join(tmp, "mail");
  // Mail files wrap long lines and write "=" as "=3D".
  const mail = fs.readdirSync(folder).sort().map((f) => fs.readFileSync(path.join(folder, f), "utf8").replace(/=\r?\n/g, "").replace(/=3D/g, "="));
  const match = mail.filter((m) => m.includes(`To: ${email}`)).at(-1)?.match(/http:\/\/\S+/);
  if (!match) throw new Error(`No email for ${email}`);
  return match[0];
}

async function join(browser: Browser, name: string, handle: string, phone = false) {
  const context = await browser.newContext(phone ? { viewport: { width: 390, height: 844 }, hasTouch: true } : { viewport: { width: 1440, height: 960 } });
  const page = await context.newPage();
  page.on("pageerror", (error) => { throw error; });
  page.on("dialog", (dialog) => dialog.accept());
  await page.goto("/signup");
  await page.getByLabel("Name", { exact: true }).fill(name);
  await page.getByLabel("Username").fill(handle);
  await page.getByLabel("Email").fill(`${handle}@example.com`);
  await page.getByLabel("Date of birth").fill("1996-04-12");
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("checkbox").check();
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByText("Confirm your email to start posting")).toBeVisible();
  await page.goto(latestLink(`${handle}@example.com`));
  await page.getByRole("button", { name: "Confirm my email" }).click();
  await expect(page.getByText("Your email is confirmed")).toBeVisible();
  return page;
}

async function shot(page: Page, name: string) {
  await page.evaluate(() => scrollTo(0, 0));
  await page.screenshot({ path: path.join(shots, `${name}.png`), fullPage: true });
  const wide = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect(wide, `${name} scrolls sideways`).toBeLessThanOrEqual(0);
}

test.beforeAll(() => fs.mkdirSync(shots, { recursive: true }));

test("post, register, reuse with credit, ask permission, dispute, appeal", async ({ browser }) => {
  const ama = await join(browser, "Ama Mensah", "ama_creates");
  const kofi = await join(browser, "Kofi Osei", "kofi", true);
  const esi = await join(browser, "Esi Asante", "esi");

  // Ama registers an original. Registration is off and the statement is unticked until she chooses.
  await ama.goto("/create");
  await expect(ama.getByRole("switch")).not.toBeChecked();
  await ama.locator("input[type=file]").setInputFiles(await picture(ama, "Eii!", "#7037d8"));
  await expect(ama.getByText("Choose a different file")).toBeVisible();
  await ama.getByLabel("Caption").fill("My original reaction picture!");
  await ama.getByRole("switch").check();
  const publish = ama.getByRole("button", { name: "Register and publish" });
  await expect(publish).toBeDisabled();
  await ama.getByLabel("Title").fill("The Eii! face");
  await ama.getByText("No, it is all mine").click();
  await ama.getByText("I made this, or have permission").click();
  await shot(ama, "create");
  await publish.click();
  await expect(ama.getByText("Your work is registered.")).toBeVisible();
  const original = new URL(ama.url()).pathname;
  await expect(ama.getByText("Unverified claim")).toBeVisible();
  await shot(ama, "passport");

  // Anyone can open the passport without an account, and shared links carry a preview.
  const visitor = await (await browser.newContext()).newPage();
  const html = await (await visitor.goto(original))!.text();
  expect(html).toContain('property="og:title"');
  await expect(visitor.getByRole("link", { name: "Sign in", exact: true }).first()).toBeVisible();

  // Kofi, on a phone, remixes it. Credit is automatic and his terms cannot be looser.
  await kofi.goto(original);
  await shot(kofi, "phone-passport");
  await kofi.getByRole("link", { name: "Reuse this" }).click();
  await expect(kofi.getByRole("heading", { name: "You can use this" })).toBeVisible();
  await kofi.locator("input[type=file]").setInputFiles(await picture(kofi, "Remix", "#197552"));
  await expect(kofi.getByText("Choose a different file")).toBeVisible();
  await kofi.getByLabel("Title").fill("Eii! remix");
  await kofi.getByText("No, the rest is mine").click();
  await expect(kofi.getByRole("group", { name: "May they use it in adverts?" }).getByRole("radio").first()).toBeDisabled();
  await kofi.getByText("I made this, or have permission").click();
  await shot(kofi, "phone-reuse");
  await kofi.getByRole("button", { name: "Register and publish" }).click();
  await expect(kofi.getByRole("heading", { name: "Made from" })).toBeVisible();
  const remix = new URL(kofi.url()).pathname;
  await kofi.goto("/");
  await expect(kofi.getByText("Made from “The Eii! face” by @ama_creates")).toBeVisible();
  await shot(kofi, "phone-home");

  // Esi wants the remix for an advert, so both creators have to agree.
  await esi.goto(remix.replace("/c/", "/reuse/"));
  await esi.getByRole("radio", { name: /Advert/ }).check();
  await expect(esi.getByRole("heading", { name: "You need permission first" })).toBeVisible();
  await esi.getByLabel("Tell them what you are making").fill("A two-week poster campaign for a juice bar in Osu.");
  await esi.getByRole("button", { name: /Ask @kofi and @ama_creates/ }).click();
  await expect(esi.getByText("Waiting for an answer")).toHaveCount(2);
  for (const creator of [kofi, ama]) {
    await creator.goto("/rights?tab=requests");
    await creator.getByRole("button", { name: "Approve" }).click();
    await expect(creator.getByText("Approved")).toBeVisible();
  }
  await esi.reload();
  await expect(esi.getByRole("heading", { name: "You can use this" })).toBeVisible();
  await shot(esi, "reuse-approved");

  // Esi disputes the original. It stays up with a label. Ama replies, and a reviewer decides.
  await esi.goto(original);
  await esi.getByRole("link", { name: /Something is wrong/ }).click();
  await esi.getByRole("radio", { name: /I made this/ }).check();
  await esi.getByLabel("What happened?").fill("I drew this picture in 2024 and posted it on my page first.");
  await esi.getByRole("checkbox").check();
  await shot(esi, "dispute");
  await esi.getByRole("button", { name: "Open dispute" }).click();
  await expect(esi.getByRole("heading", { name: "I made this" })).toBeVisible();
  const ref = new URL(esi.url()).pathname.split("/").at(-1)!;
  await esi.getByLabel("What does this show?").fill("Dated sketch");
  await esi.getByLabel("File (optional)").setInputFiles(await picture(esi, "Sketch", "#80500a"));
  await esi.getByRole("button", { name: "Add evidence" }).click();
  await expect(esi.getByText("Dated sketch", { exact: true })).toBeVisible();
  await shot(esi, "claim");
  await visitor.reload();
  await expect(visitor.getByText("Disputed", { exact: true })).toBeVisible();

  await ama.goto(`/claims/${ref}`);
  await expect(ama.getByText("The other person added 1 item")).toBeVisible();
  await expect(ama.getByText("Dated sketch", { exact: true })).toHaveCount(0);
  await ama.getByLabel("Your reply").fill("I drew it myself and I have the layered file.");
  await ama.getByRole("button", { name: "Send reply" }).click();
  await expect(ama.getByRole("heading", { name: /^Reply/ })).toBeVisible();

  const decide = async (handle: string, outcome: RegExp) => {
    const reviewer = await join(browser, `Reviewer ${handle}`, handle);
    const env = { ...process.env, DEBUG: "1", DB_NAME: process.env.E2E_DB_NAME ?? "hivora_e2e" };
    execFileSync(python, ["manage.py", "make_reviewer", `${handle}@example.com`], { cwd: backend, env });
    await reviewer.goto("/staff");
    await reviewer.getByLabel("Your password").fill(PASSWORD);
    await reviewer.getByRole("button", { name: "Open review area" }).click();
    await reviewer.getByRole("link", { name: /The Eii! face/ }).click();
    await expect(reviewer.getByText("Dated sketch", { exact: true })).toBeVisible();
    await reviewer.getByRole("radio", { name: outcome }).check();
    await reviewer.getByLabel("Reasons").fill("The dated sketch and the layered file were compared side by side.");
    await shot(reviewer, `staff-${handle}`);
    await reviewer.getByRole("button", { name: "Record decision" }).click();
    await expect(reviewer.getByRole("button", { name: "Record decision" })).toHaveCount(0);
  };
  await decide("reviewer_one", /^Uphold/);
  await visitor.reload();
  await expect(visitor.getByText("Credit corrected")).toBeVisible();
  await expect(visitor.getByText("Esi Asante").first()).toBeVisible();
  await kofi.goto("/rights");
  await expect(kofi.getByText(/Terms to agree by/)).toBeVisible();

  await ama.reload();
  await ama.getByLabel("Why is the decision wrong?").fill("The sketch is dated after my first post of this picture.");
  await ama.getByRole("button", { name: "Appeal" }).click();
  await expect(ama.getByText("Under appeal")).toBeVisible();
  await decide("reviewer_two", /^Do not uphold/);
  await visitor.reload();
  await expect(visitor.getByText("Unverified claim")).toBeVisible();
  await expect(visitor.getByText("Ama Mensah").first()).toBeVisible();

  for (const [name, url] of [["home", "/"], ["discover", "/discover"], ["rights", "/rights"], ["lineage", `${original}/lineage`],
    ["profile", "/u/ama_creates"], ["notifications", "/notifications"], ["settings", "/settings"]]) {
    await ama.goto(url);
    await expect(ama.getByText("Loading…")).toHaveCount(0);
    await ama.waitForLoadState("networkidle");
    await shot(ama, name);
  }
});

test("a dropped connection does not lose the upload", async ({ browser }) => {
  const page = await join(browser, "Yaw Boateng", "yaw");
  await page.goto("/create");
  let dropped = 0;
  await page.route("**/api/v1/uploads/*?offset=*", (route) => (dropped++ < 2 ? route.abort() : route.continue()));
  await page.locator("input[type=file]").setInputFiles(await picture(page, "Offline", "#3a62a8"));
  await expect(page.getByText("Connection lost. Trying again…")).toBeVisible();
  await expect(page.getByText("Choose a different file")).toBeVisible({ timeout: 20_000 });
  await page.getByRole("button", { name: "Publish" }).click();
  await expect(page.getByRole("heading", { name: "Post", exact: true })).toBeVisible();
  await page.getByLabel("Write a comment").fill("First!");
  await page.getByRole("button", { name: "Send" }).click();
  await expect(page.getByText("First!")).toBeVisible();
});

test("sign in and password reset", async ({ page }) => {
  await page.goto("/rights");
  await expect(page).toHaveURL(/\/login\?next=%2Frights/);
  await shot(page, "login");
  await page.goto("/forgot");
  await page.getByLabel("Email").fill("yaw@example.com");
  await page.getByRole("button", { name: "Send link" }).click();
  await expect(page.getByText("a link is on its way")).toBeVisible();
  await page.goto(latestLink("yaw@example.com"));
  await page.getByLabel("New password").fill("another-long-phrase-77");
  await page.getByRole("button", { name: "Save password" }).click();
  await expect(page.getByText("Your password is changed")).toBeVisible();
  await page.goto("/login?next=https://evil.example");
  await page.getByLabel("Email").fill("yaw@example.com");
  await page.getByLabel("Password").fill("another-long-phrase-77");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL("http://localhost:3100/");
});

test("sign in with Google", async ({ page, browser }) => {
  await (await join(browser, "Kojo Antwi", "kojo")).close();
  // A stand-in for Google. It hands the code back and answers the server with who signed in.
  const who = { sub: "g-77", email: "abena@example.com", name: "Abena Darko" };
  let nonce = "";
  const google = http.createServer((request, response) => {
    const url = new URL(request.url!, "http://localhost:8200");
    if (url.pathname === "/auth") {
      nonce = url.searchParams.get("nonce")!;
      const back = `${url.searchParams.get("redirect_uri")}?code=ok&state=${url.searchParams.get("state")}`;
      return void response.writeHead(302, { Location: back }).end();
    }
    const claims = { iss: "https://accounts.google.com", aud: "e2e-client", exp: Date.now() / 1000 + 600, nonce, email_verified: true, ...who };
    response.setHeader("Content-Type", "application/json");
    response.end(JSON.stringify({ id_token: `x.${Buffer.from(JSON.stringify(claims)).toString("base64url")}.x` }));
  });
  await new Promise<void>((ready) => google.listen(8200, ready));
  try {
    page.on("dialog", (dialog) => dialog.accept());
    await page.goto("/signup?next=/rights");
    await shot(page, "google-signup");
    await page.getByRole("link", { name: "Continue with Google" }).click();
    await expect(page.getByLabel("Name", { exact: true })).toHaveValue("Abena Darko");
    await page.getByLabel("Username").fill("abena");
    await page.getByLabel("Date of birth").fill("1997-09-01");
    await page.getByRole("checkbox").check();
    await shot(page, "google-join");
    await page.getByRole("button", { name: "Create account" }).click();
    await expect(page).toHaveURL("http://localhost:3100/rights");
    await page.goto("/settings");
    await page.getByRole("button", { name: "Sign out" }).click();
    await page.waitForURL(/\/login/);
    await page.goto("/login");
    await page.getByRole("link", { name: "Continue with Google" }).click();
    await expect(page).toHaveURL("http://localhost:3100/");
    await page.goto("/settings");
    await expect(page.getByText("You sign in with Google.")).toBeVisible();
    await page.getByText("Delete my account").click();
    await page.getByRole("button", { name: "Delete account" }).click();
    await page.waitForURL(/\/login/);
    await page.goto("/login");

    who.sub = "g-78";
    who.email = "kojo@example.com";
    await page.getByRole("link", { name: "Continue with Google" }).click();
    await page.getByLabel("Your Hivora password").fill(PASSWORD);
    await page.getByRole("button", { name: "Connect and sign in" }).click();
    await expect(page).toHaveURL("http://localhost:3100/");
  } finally {
    google.closeAllConnections();
    google.close();
  }
});
