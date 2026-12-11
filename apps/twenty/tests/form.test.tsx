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
  const button = host.querySelector("button")!;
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
  await act(async () => host.querySelector("button")!.click());
  expect(submit).not.toHaveBeenCalled();
  expect(host.querySelector("#max_revenue")?.getAttribute("aria-invalid")).toBe(
    "true",
  );
  expect(host.querySelector<HTMLSelectElement>("#min_revenue")?.value).toBe(
    "1B",
  );
});
