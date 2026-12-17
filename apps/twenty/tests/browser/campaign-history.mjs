import assert from "node:assert/strict";
import { chromium } from "playwright-core";

const url = process.env.TWENTY_TEST_FORM_URL;
const storageState = process.env.TWENTY_TEST_STORAGE_STATE;
const names = [
  process.env.TWENTY_TEST_EMPTY_CAMPAIGN ?? "Témoin vide",
  process.env.TWENTY_TEST_FILLED_CAMPAIGN ?? "Témoin rempli",
];
if (!url || !storageState)
  throw new Error(
    "Renseignez TWENTY_TEST_FORM_URL et TWENTY_TEST_STORAGE_STATE.",
  );

async function activate(page, control, reverse = false) {
  await control.waitFor();
  for (let step = 0; step < 150; step++) {
    if (await control.evaluate((el) => el === document.activeElement)) {
      await page.keyboard.press("Enter");
      return;
    }
    await page.keyboard.press(reverse ? "Shift+Tab" : "Tab");
  }
  throw new Error("Commande inaccessible au clavier · " + control);
}

async function expectFocus(page, target) {
  await target.waitFor();
  await page.waitForFunction(
    (el) => el === document.activeElement,
    await target.elementHandle(),
  );
}

const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM_EXECUTABLE_PATH,
});
try {
  const page = await browser.newPage({
    storageState,
    viewport: { width: 1480, height: 900 },
  });
  await page.goto(url, { waitUntil: "domcontentloaded" });
  const detail = page.locator(".campaign-detail");
  const title = detail.getByRole("heading", { level: 1 });
  for (const [index, name] of names.entries()) {
    const row = page.getByRole("button", { name, exact: true });
    for (const view of ["Fiche", "Bilan"]) {
      await activate(page, row);
      await expectFocus(page, title);
      assert.equal(await title.innerText(), "Fiche · " + name);
      if (view === "Bilan") {
        await activate(
          page,
          detail.getByRole("button", { name: "Bilan" }),
        );
        await expectFocus(page, title);
        assert.equal(await title.innerText(), "Bilan · " + name);
        assert.equal(
          await detail.locator(".campaign-ring").count(),
          index === 0 ? 0 : 3,
        );
      }
      assert.equal(
        await detail.locator('[aria-current="page"]').innerText(),
        view,
      );
      await activate(
        page,
        detail.getByRole("button", { name: "Campagnes sectorielles" }),
        true,
      );
      await detail.waitFor({ state: "detached" });
      await expectFocus(page, row);
    }
  }
} finally {
  await browser.close();
}
