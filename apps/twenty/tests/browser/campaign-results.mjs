import assert from "node:assert/strict";
import { chromium } from "playwright-core";

const url = process.env.TWENTY_TEST_FORM_URL;
const storageState = process.env.TWENTY_TEST_STORAGE_STATE;
if (!url || !storageState)
  throw new Error("Session de recette Twenty requise.");
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM_EXECUTABLE_PATH,
});
try {
  for (const width of [360, 960]) {
    const page = await browser.newPage({
      storageState,
      viewport: { width: 1400, height: 1000 },
    });
    await page.addInitScript(
      (w) => localStorage.setItem("sidePanelWidth", String(w + 1)),
      width,
    );
    for (const name of ["Témoin vide", "Témoin rempli"]) {
      await page.goto(url, { waitUntil: "domcontentloaded" });
      await page.getByRole("button", { name, exact: true }).click();
      const detail = page.locator(".campaign-detail");
      await detail
        .getByRole("button", { name: "Bilan", exact: true })
        .click();
      const results = detail.locator(".campaign-results");
      await results.waitFor();
      // Les libellés et valeurs doivent se suffire à eux-mêmes en niveaux de gris.
      await page.addStyleTag({
        content: ".campaign-detail { filter: grayscale(1); }",
      });
      const metrics = await results.evaluate((el) => {
        const labels = [...el.querySelectorAll("li span")];
        const last = el.lastElementChild;
        return {
          width: el.clientWidth,
          overflow: el.scrollWidth - el.clientWidth,
          bottom:
            el.getBoundingClientRect().bottom -
            last.getBoundingClientRect().bottom,
          truncated: labels.filter(
            (s) =>
              !s.getClientRects().length || s.scrollWidth > s.clientWidth + 1,
          ).length,
          legends: labels.map((s) => s.textContent),
        };
      });
      assert.equal(metrics.width, width);
      assert.equal(metrics.overflow, 0);
      assert.equal(metrics.truncated, 0);
      assert(metrics.bottom >= 0 && metrics.bottom <= 24);
      if (name === "Témoin rempli") {
        for (const label of [
          "Valides",
          "24 %",
          "40 %",
          "18 %",
          "Autres",
          "Non vérifiés",
        ])
          assert(metrics.legends.includes(label), label);
        assert.match(await results.innerText(), /50 contacts reçus/);
        assert.match(await results.innerText(), /30 contacts avec e-mail/);
      } else {
        assert.match(await results.innerText(), /Non calculable/);
      }
      console.log(name, {
        width,
        margeBasse: metrics.bottom,
        débordement: metrics.overflow,
      });
    }
    await page.close();
  }
} finally {
  await browser.close();
}
