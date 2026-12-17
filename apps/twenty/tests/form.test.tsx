// @vitest-environment happy-dom
import { createRequire } from "node:module";
import { act, type ReactNode } from "react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { CampaignForm } from "../src/components/CampaignForm";

const {
  createRoot,
}: {
  createRoot: (el: HTMLElement) => {
    render: (node: ReactNode) => void;
    unmount: () => void;
  };
} = createRequire(import.meta.url)("react-dom/client");
let host: HTMLElement;
let root: ReturnType<typeof createRoot>;
const submit = vi.fn().mockResolvedValue(undefined);

beforeEach(async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  host = document.createElement("main");
  document.body.append(host);
  root = createRoot(host);
  submit.mockClear();
  await act(async () => root.render(<CampaignForm submit={submit} />));
});
afterEach(async () => {
  await act(async () => root.unmount());
  host.remove();
  vi.unstubAllGlobals();
});

it("envoie le secteur et la localisation, une fois malgré un double clic", async () => {
  await click("#company_industry");
  const checks = Array.from(host.querySelectorAll("label")).filter((label) =>
    ["construction", "morocco"].includes(label.textContent?.trim() ?? ""),
  );
  await act(async () => {
    checks[0].querySelector("input")!.click();
    checks
      .find((label) => label.textContent?.trim() === "construction")!
      .querySelector("input")!
      .click();
  });
  const button = host.querySelector<HTMLButtonElement>("#launch-campaign")!;
  await act(async () => {
    button.click();
    button.click();
  });
  expect(submit).toHaveBeenCalledTimes(1);
  expect(submit.mock.calls[0][0]).toMatchObject({
    fetch_count: 100,
    file_name: "Prospects",
    company_industry: ["construction"],
    contact_location: ["morocco"],
  });
});
it("garde les bornes et indique le champ à corriger", async () => {
  for (const [key, value] of [
    ["min_revenue", "1B"],
    ["max_revenue", "100M"],
  ]) {
    const select = host.querySelector<HTMLSelectElement>("#" + key)!;
    await act(async () => {
      select.value = value;
      select.dispatchEvent(new Event("change", { bubbles: true }));
    });
  }
  await act(async () =>
    host.querySelector<HTMLButtonElement>("#launch-campaign")!.click(),
  );
  expect(submit).not.toHaveBeenCalled();
  expect(host.querySelector("#max_revenue")?.getAttribute("aria-invalid")).toBe(
    "true",
  );
  expect(host.querySelector<HTMLSelectElement>("#min_revenue")?.value).toBe(
    "1B",
  );
});

async function click(selector: string) {
  await act(async () => host.querySelector<HTMLElement>(selector)!.click());
}
async function input(selector: string, value: string) {
  const element = host.querySelector<HTMLInputElement>(selector)!;
  await act(async () => {
    Object.getOwnPropertyDescriptor(
      Object.getPrototypeOf(element),
      "value",
    )!.set!.call(element, value);
    element.dispatchEvent(
      new Event(element.tagName === "SELECT" ? "change" : "input", {
        bubbles: true,
      }),
    );
  });
}
async function key(element: Element, value: string) {
  await act(async () =>
    element.dispatchEvent(
      new KeyboardEvent("keydown", { key: value, bubbles: true }),
    ),
  );
}
it("recherche, parcourt et retire des secteurs sans perdre les autres choix ni le focus", async () => {
  await click("#company_industry");
  const panel = "#company_industry-options";
  const search = panel + " input[type=search]";
  expect(document.activeElement).toBe(host.querySelector(search));
  await input(search, "absent-123");
  expect(host.textContent).toContain("Aucun secteur trouvé");
  const button = (label: string) =>
    Array.from(host.querySelectorAll("button")).find(
      (b) => b.textContent === label,
    )!;
  await act(async () => button("Effacer la recherche").click());
  const options = Array.from(
    host.querySelectorAll<HTMLInputElement>(panel + " input[type=checkbox]"),
  );
  await key(options[0], "ArrowDown");
  expect(document.activeElement).toBe(options[1]);
  const chosen = options.slice(0, 6);
  for (const option of chosen) await act(async () => option.click());
  await input(search, "INFORMATION TECHNOLOGY");
  expect(host.querySelectorAll(panel + " input[type=checkbox]")).toHaveLength(
    1,
  );
  await key(host.querySelector(search)!, "Escape");
  expect(document.activeElement?.id).toBe("company_industry");
  await act(async () => button("+3 autres").click());
  await click('[aria-label="Retirer ' + chosen[4].value + '"]');
  expect(document.activeElement?.getAttribute("aria-label")).toBe(
    "Retirer " + chosen[5].value,
  );
  await act(async () => button("Réduire").click());
  expect(button("+2 autres")).toBeTruthy();
  await click("#company_not_industry");
  expect(
    host.querySelectorAll("#company_not_industry-options input:checked"),
  ).toHaveLength(0);
  await click("#company_industry");
  expect(host.querySelector<HTMLInputElement>(search)?.value).toBe("");
  expect(host.querySelectorAll(panel + " input:checked")).toHaveLength(5);
});
it.each(["", "0", "-1", "1.5"])(
  "refuse le volume %s et conserve les villes et les bornes",
  async (value) => {
    await input("#contact_city", "Casablanca\n\nRabat");
    await input("#fetch_count", value);
    await input("#min_revenue", "10M");
    await input("#max_revenue", "5M");
    await click("#launch-campaign");
    expect(document.activeElement?.id).toBe("fetch_count");
    expect(host.querySelectorAll("[aria-invalid=true]")).toHaveLength(2);
    expect(submit).not.toHaveBeenCalled();
    await input("#fetch_count", "1");
    expect(host.querySelectorAll("[aria-invalid=true]")).toHaveLength(1);
    await input("#max_revenue", "10M");
    await click("#launch-campaign");
    expect(submit.mock.calls[0][0]).toMatchObject({
      fetch_count: 1,
      contact_city: ["Casablanca", "Rabat"],
      min_revenue: "10M",
      max_revenue: "10M",
    });
  },
);

it.each([
  ["25M", ""],
  ["", "10M"],
])("accepte une borne seule (%s, %s)", async (min, max) => {
  await input("#min_revenue", min);
  await input("#max_revenue", max);
  await click("#launch-campaign");
  const criteria = submit.mock.calls[0][0];
  expect(criteria.min_revenue).toBe(min || undefined);
  expect(criteria.max_revenue).toBe(max || undefined);
});

it("propose le rejeu incertain puis explique le refus définitif", async () => {
  submit
    .mockResolvedValueOnce({ campaign_id: "a", code: "admission_unknown" })
    .mockResolvedValueOnce({
      campaign_id: "a",
      code: "admission_refused",
      reason: "La file a refusé la demande.",
    });
  await click("#launch-campaign");
  expect(host.querySelector("#launch-campaign")?.textContent).toBe(
    "Réessayer le lancement",
  );
  expect(host.textContent).toContain("Lancement à vérifier");
  await click("#launch-campaign");
  expect(host.querySelector("#launch-campaign")).toBeNull();
  expect(host.textContent).toContain("Échec au lancement");
  expect(host.textContent).toContain("La file a refusé la demande.");
});

it("rouvre une liste sans recherche sur sa première case cochée et restitue le texte vide", async () => {
  await click("#functional_level");
  const boxes = host.querySelectorAll<HTMLInputElement>(
    "#functional_level-options input",
  );
  expect(document.activeElement).toBe(boxes[0]);
  await act(async () => boxes[2].click());
  await key(boxes[2], "Escape");
  await click("#functional_level");
  expect(document.activeElement).toBe(
    host.querySelectorAll("#functional_level-options input")[2],
  );
  await key(document.activeElement!, "Escape");
  await click('[aria-label="Retirer ' + boxes[2].value + '"]');
  expect(document.activeElement?.id).toBe("functional_level");
  expect(host.querySelector("#functional_level")?.textContent).toContain(
    "Choisir des valeurs",
  );
  expect(
    host.querySelectorAll("#email_status-options input[type=checkbox]"),
  ).toHaveLength(3);
});
