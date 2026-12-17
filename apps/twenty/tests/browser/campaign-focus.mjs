import assert from "node:assert/strict";
import { setTimeout as delay } from "node:timers/promises";
import { chromium } from "playwright-core";

const { TWENTY_TEST_FORM_URL: url, TWENTY_TEST_STORAGE_STATE: storageState } =
  process.env;
if (!url || !storageState)
  throw new Error(
    "Renseignez TWENTY_TEST_FORM_URL et TWENTY_TEST_STORAGE_STATE.",
  );

async function expectFocus(locator) {
  const page = locator.page();
  // Resolve the locator again when a remote render replaces the DOM node.
  const deadline = Date.now() + 5000;
  do {
    if (
      await locator.evaluateAll(
        (nodes) => nodes.length === 1 && nodes[0] === document.activeElement,
      )
    )
      return;
    await delay(50);
  } while (Date.now() < deadline);
  const active = await page.evaluate(() => {
    const el = document.activeElement;
    return [
      el?.tagName,
      el?.id,
      el?.getAttribute("aria-label"),
      el?.getAttribute("value"),
    ]
      .filter(Boolean)
      .join(" ");
  });
  throw new Error("Focus attendu sur " + locator + ", observé sur " + active);
}

// Tabuler depuis la position réelle du navigateur. Aucun appel à focus() depuis le test.
async function tabTo(page, locator) {
  for (let i = 0; i < 120; i++) {
    if (await locator.evaluate((el) => el === document.activeElement)) return;
    await page.keyboard.press("Tab");
  }
  throw new Error("Commande inaccessible par Tab : " + locator);
}

async function verify(browser, width) {
  const context = await browser.newContext({
    storageState,
    viewport: { width: width + 320, height: 880 },
  });
  try {
    const page = await context.newPage();
    const launches = [];
    page.on("request", (request) => {
      if (
        request.method() === "POST" &&
        new URL(request.url()).pathname.endsWith(
          "/recherche-par-secteur/lancer",
        )
      )
        launches.push(request.url());
    });
    await page.goto(url, { waitUntil: "domcontentloaded" });
    await page
      .getByRole("button", { name: "Nouvelle campagne" })
      .click({ timeout: 120000 });
    const form = page.locator(".campaign-form");
    await form.waitFor();
    for (let i = 0; i < 5; i++) {
      const actual = Math.round((await form.boundingBox()).width);
      if (actual === width) break;
      await page.setViewportSize({
        width: page.viewportSize().width + width - actual,
        height: 880,
      });
      await page
        .waitForFunction(
          (w) =>
            Math.round(
              document.querySelector(".campaign-form").getBoundingClientRect()
                .width,
            ) === w,
          width,
          { timeout: 1000 },
        )
        .catch(() => {});
    }
    assert.equal(Math.round((await form.boundingBox()).width), width);
    const sector = form.locator("#company_industry");
    const choices = form.locator("#company_industry-options");
    const search = choices.getByRole("searchbox");
    await tabTo(page, sector);
    await page.keyboard.press("Space");
    await expectFocus(search);
    await page.keyboard.press("Tab");
    const boxes = choices.getByRole("checkbox");
    await expectFocus(boxes.first());
    const selected = [];
    for (let i = 0; i < 6; i++) {
      if (i) await page.keyboard.press("ArrowDown");
      await expectFocus(boxes.nth(i));
      selected.push(await boxes.nth(i).inputValue());
      await page.keyboard.press("Space");
      await page.waitForFunction(
        (el) => el.checked,
        await boxes.nth(i).elementHandle(),
      );
    }
    await page.keyboard.press("ArrowUp");
    await expectFocus(boxes.nth(4));
    await page.keyboard.press("Shift+Tab");
    await expectFocus(search);
    await page.keyboard.press("Escape");
    await expectFocus(sector);
    const expand = form.getByRole("button", { name: "+3 autres", exact: true });
    await tabTo(page, expand);
    await page.keyboard.press("Enter");
    const remove = (value) =>
      form.getByRole("button", { name: "Retirer " + value, exact: true });
    await tabTo(page, remove(selected[4]));
    await page.keyboard.press("Enter");
    await expectFocus(remove(selected[5]));
    for (const value of [
      selected[0],
      selected[1],
      selected[2],
      selected[3],
      selected[5],
    ]) {
      await tabTo(page, remove(value));
      await page.keyboard.press("Enter");
      await remove(value).waitFor({ state: "detached" });
    }
    await expectFocus(sector);
    await page.keyboard.press("Enter");
    await expectFocus(search);
    await tabTo(page, choices.getByRole("button", { name: "Fermer" }));
    await page.keyboard.press("Enter");
    await expectFocus(sector);

    const level = form.locator("#functional_level");
    const levels = form
      .locator("#functional_level-options")
      .getByRole("checkbox");
    await tabTo(page, level);
    await page.keyboard.press("Enter");
    await expectFocus(levels.first());
    await page.keyboard.press("ArrowDown");
    await expectFocus(levels.nth(1));
    await page.keyboard.press("Space");
    await page.keyboard.press("Escape");
    await expectFocus(level);
    await page.keyboard.press("Space");
    await expectFocus(levels.nth(1));
    await page.keyboard.press("Escape");
    await expectFocus(level);

    const volume = form.locator("#fetch_count");
    const maximum = form.locator("#max_revenue");
    const launch = form.locator("#launch-campaign");
    await form.locator("#contact_city").fill("Casablanca\nRabat");
    await form.locator("#min_revenue").selectOption("10M");
    await maximum.selectOption("5M");
    for (const value of ["", "0", "-1", "1.5"]) {
      await volume.fill(value);
      await tabTo(page, launch);
      await page.keyboard.press("Enter");
      await expectFocus(volume);
      assert.match(
        await form.locator("#fetch_count-error").innerText(),
        /entier positif/,
      );
    }
    await volume.fill("1");
    await tabTo(page, launch);
    await page.keyboard.press("Enter");
    await expectFocus(maximum);
    assert.match(
      await form.locator("#max_revenue-error").innerText(),
      /supérieur ou égal/,
    );
    await maximum.selectOption("25M");
    await form.getByRole("alert").waitFor({ state: "detached" });
    assert.equal(
      await form.locator("#contact_city").inputValue(),
      "Casablanca\nRabat",
    );
    assert.deepEqual(launches, []);
    console.log("Focus, retraits et validation réussis à " + width + " px.");
  } finally {
    await context.close();
  }
}

const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM_EXECUTABLE_PATH,
});
try {
  for (const width of [360, 960]) await verify(browser, width);
} finally {
  await browser.close();
}
