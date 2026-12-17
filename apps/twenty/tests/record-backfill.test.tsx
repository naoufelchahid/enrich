// @vitest-environment happy-dom
import { createRequire } from "node:module";
import { act, type ReactNode } from "react";
import { expect, it, vi } from "vitest";
import { AttemptForm, BackfillForm } from "../src/components/TrackingForms";

const { post } = vi.hoisted(() => ({ post: vi.fn() }));
vi.mock("../src/components/campaign-client", () => ({ crm: { post } }));
const { createRoot } = createRequire(import.meta.url)("react-dom/client") as {
  createRoot: (node: Element) => {
    render: (node: ReactNode) => void;
    unmount: () => void;
  };
};

it.each(["people", "companies"] as const)(
  "prévisualise et applique les valeurs affichées depuis la fiche %s",
  async (kind) => {
    vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
    const host = document.createElement("div"),
      root = createRoot(host);
    const id = crypto.randomUUID();
    const key = kind === "people" ? "city" : "activitySector";
    const field = { label: key, status: "proposé", value: "valeur démontrée" };
    post
      .mockReset()
      .mockResolvedValueOnce({
        fields: { [key]: field },
        canApply: true,
        modified: 0,
      })
      .mockResolvedValueOnce({
        fields: {
          [key]: { ...field, status: "ignoré — renseigné entre-temps" },
        },
        canApply: true,
        modified: 0,
      });
    try {
      await act(async () => root.render(<BackfillForm kind={kind} id={id} />));
      await act(async () => host.querySelector("button")!.click());
      expect(post).toHaveBeenNthCalledWith(
        1,
        "/s/recherche-par-secteur/rattrapage",
        { kind, id },
      );
      expect(host.textContent).toContain("valeur démontrée");
      await act(async () => host.querySelectorAll("button")[1].click());
      expect(post).toHaveBeenNthCalledWith(
        2,
        "/s/recherche-par-secteur/rattrapage",
        { kind, id, displayed: { [key]: field.value } },
      );
      expect(host.textContent).toContain("ignoré — renseigné entre-temps");
      expect(host.textContent).toContain("0 champ(s) modifié(s)");
    } finally {
      await act(async () => root.unmount());
      vi.unstubAllGlobals();
    }
  },
);

it("double validation du formulaire People, avec une seule référence réservée", async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const host = document.createElement("div"),
    root = createRoot(host);
  const id = crypto.randomUUID(),
    reference = crypto.randomUUID();
  post
    .mockReset()
    .mockResolvedValueOnce({ id: reference })
    .mockResolvedValueOnce({ recorded: true });
  try {
    await act(async () => root.render(<AttemptForm id={id} />));
    const input = host.querySelector("input")!;
    await act(async () => {
      input.value = "2025-01-10T09:45";
      input.dispatchEvent(new Event("input", { bubbles: true }));
    });
    const button = host.querySelector("button")!;
    await act(async () => {
      button.click();
      button.click();
    });
    expect(post).toHaveBeenCalledTimes(2);
    expect(post).toHaveBeenNthCalledWith(1, "/s/recherche-par-secteur/essai", {
      person: id,
      action: "prepare",
    });
    expect(post).toHaveBeenNthCalledWith(2, "/s/recherche-par-secteur/essai", {
      person: id,
      attempt: {
        id: reference,
        date: new Date(input.value).toISOString(),
        result: "SENT",
      },
    });
    expect(host.textContent).toContain("Essai enregistré.");
  } finally {
    await act(async () => root.unmount());
    vi.unstubAllGlobals();
  }
});
