import "./daisy.css";
import "./controls.css";
import { useRef, useState } from "react";
import { crm } from "./campaign-client";

type Preview = {
  fields: Record<
    string,
    { label: string; status: string; value: string | null }
  >;
  modified: number;
  canApply: boolean;
};
type Target = { id: string; kind: "people" | "companies" };

export function BackfillForm({ id, kind }: Target) {
  const [result, setResult] = useState<Preview>();
  const [applied, setApplied] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const proposals = Object.fromEntries(
    Object.entries(result?.fields ?? {}).flatMap(([key, field]) =>
      field.status === "proposé" && field.value !== null
        ? [[key, field.value]]
        : [],
    ),
  );
  async function run(apply: boolean) {
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      setResult(
        await crm.post<Preview>("/s/recherche-par-secteur/rattrapage", {
          kind,
          id,
          ...(apply ? { displayed: proposals } : {}),
        }),
      );
      setApplied(apply);
    } catch {
      setError(
        "Le rattrapage a échoué. Vérifiez votre accès à la fiche et réessayez.",
      );
    } finally {
      setBusy(false);
    }
  }
  return (
    <section>
      <button
        className="ev-btn"
        disabled={busy}
        onClick={() => void run(false)}
      >
        Prévisualiser le rattrapage
      </button>
      {result && (
        <>
          <dl>
            {Object.entries(result.fields).map(([key, field]) => (
              <div key={key}>
                <dt>{field.label}</dt>
                <dd>
                  {field.value && <>{field.value} · </>}
                  {field.status}
                </dd>
              </div>
            ))}
          </dl>
          {applied && (
            <p role="status">{result.modified} champ(s) modifié(s).</p>
          )}
          {result.canApply && Object.keys(proposals).length > 0 ? (
            <button
              className="ev-btn"
              disabled={busy}
              onClick={() => void run(true)}
            >
              Appliquer le rattrapage
            </button>
          ) : (
            <p>
              {result.canApply
                ? "Aucune proposition à appliquer."
                : "Prévisualisation seule : l’écriture conditionnelle est indisponible."}
            </p>
          )}
        </>
      )}
      {error && (
        <p className="ev-alert ev-alert-error ev-alert-soft" role="alert">
          {error}
        </p>
      )}
    </section>
  );
}

export function AttemptForm({ id }: { id: string }) {
  const [date, setDate] = useState("");
  const [result, setResult] = useState("SENT");
  const [state, setState] = useState<"ready" | "busy" | "done" | "error">(
    "ready",
  );
  const formId = useRef<string | null>(null);
  const submitting = useRef(false);
  async function submit() {
    if (submitting.current || state === "done") return;
    submitting.current = true;
    setState("busy");
    try {
      const effectiveDate = new Date(date).toISOString();
      formId.current ??= (
        await crm.post<{ id: string }>("/s/recherche-par-secteur/essai", {
          person: id,
          action: "prepare",
        })
      ).id;
      await crm.post("/s/recherche-par-secteur/essai", {
        person: id,
        attempt: {
          id: formId.current,
          date: effectiveDate,
          result,
        },
      });
      setState("done");
    } catch {
      setState("error");
    } finally {
      submitting.current = false;
    }
  }
  if (state === "done")
    return (
      <section>
        <p role="status">Essai enregistré.</p>
        <button
          className="ev-btn"
          onClick={() => {
            formId.current = null;
            setDate("");
            setResult("SENT");
            setState("ready");
          }}
        >
          Consigner un autre essai
        </button>
      </section>
    );
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        void submit();
      }}
    >
      <p>Consignez un essai déjà effectué.</p>
      <label>
        Date effective{" "}
        <input
          className="ev-input"
          required
          type="datetime-local"
          value={date}
          onInput={(e) => setDate(e.currentTarget.value)}
        />
      </label>
      <label>
        Résultat{" "}
        <select
          className="ev-select"
          value={result}
          onChange={(e) => setResult(e.target.value)}
        >
          <option value="SENT">Succès</option>
          <option value="FAILED">Échec</option>
        </select>
      </label>
      <button
        className="ev-btn"
        disabled={!date || state === "busy"}
        type="button"
        onClick={() => void submit()}
      >
        Consigner un essai d’envoi
      </button>
      {state === "error" && (
        <p className="ev-alert ev-alert-error ev-alert-soft" role="alert">
          Vérifiez la date et réessayez.
        </p>
      )}
    </form>
  );
}
