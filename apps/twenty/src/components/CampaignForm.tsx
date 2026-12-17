import "./daisy.css";
import "./controls.css";
import { useRef, useState } from "react";
import { direction, fields, groups, type Criteria } from "../criteria";
export type { Criteria } from "../criteria";
import { MultipleChoice } from "./CampaignMultipleChoice";
import "./campaign-form.css";
import "./campaign-layout.css";

export type SubmissionResult = {
  campaign_id: string;
  state?: string;
  code?: string;
  reason?: string;
};
function validate(values: Record<string, string>) {
  const issues: Record<string, string> = {};
  if (
    !Number.isSafeInteger(Number(values.fetch_count)) ||
    Number(values.fetch_count) < 1
  )
    issues.fetch_count = "Saisissez un nombre entier positif";
  const bounds = fields.min_revenue.enum!;
  if (
    values.min_revenue &&
    values.max_revenue &&
    bounds.indexOf(values.min_revenue) > bounds.indexOf(values.max_revenue)
  )
    issues.max_revenue = "Le maximum doit être supérieur ou égal au minimum";
  return issues;
}

export function CampaignForm({
  submit,
  onBack,
}: {
  submit: (criteria: Criteria) => Promise<SubmissionResult | void>;
  onBack?: () => void;
}) {
  const [busy, setBusy] = useState(false);
  const sending = useRef(false);
  const [result, setResult] = useState<SubmissionResult>();
  const [values, setValues] = useState<Record<string, string>>({
    file_name: "Prospects",
    fetch_count: "100",
  });
  const [choices, setChoices] = useState<Record<string, string[]>>({});
  const [validated, setValidated] = useState(false);
  const controls = useRef<Record<string, HTMLElement | null>>({});
  const issues = validate(values);
  function change(key: string, value: string) {
    setValues((previous) => ({ ...previous, [key]: value }));
  }
  const refused = result?.code === "admission_refused";
  async function send() {
    if (sending.current || refused) return;
    setValidated(true);
    const invalid = Object.keys(issues)[0];
    if (invalid) {
      controls.current[invalid]?.focus?.();
      return;
    }
    const criteria: Criteria = {};
    for (const [key, field] of Object.entries(fields)) {
      const raw = values[key] ?? "";
      if (field.type === "array")
        criteria[key] = field.items?.enum
          ? (choices[key] ?? [])
          : raw.split("\n").filter((line) => line.trim());
      else if (field.type === "integer") criteria[key] = Number(raw);
      else if (raw) criteria[key] = raw;
    }
    criteria.file_name ||= "Prospects";
    sending.current = true;
    setBusy(true);
    try {
      setResult((await submit(criteria)) || undefined);
    } catch {
      setResult({ campaign_id: "", code: "admission_unknown" });
    } finally {
      sending.current = false;
      setBusy(false);
    }
  }
  return (
    <div className="campaign-module">
      <form
        className="campaign-form"
        aria-label="Critères de recherche"
        onSubmit={(event) => event.preventDefault()}
      >
        <h1>Nouvelle campagne</h1>
        {groups.map(([group, labels]) => (
          <fieldset
            className="campaign-card"
            key={group}
            disabled={busy || !!result}
          >
            <legend>{group}</legend>
            <div className="campaign-grid">
              {Object.entries(labels).map(([key, label]) => {
                const field = fields[key];
                if (field.items?.enum)
                  return (
                    <MultipleChoice
                      key={key}
                      field={key}
                      label={label}
                      options={field.items.enum}
                      selected={choices[key] ?? []}
                      toggle={(value) =>
                        setChoices((prev) => {
                          const list = prev[key] ?? [];
                          return {
                            ...prev,
                            [key]: list.includes(value)
                              ? list.filter((v) => v !== value)
                              : [...list, value],
                          };
                        })
                      }
                    />
                  );
                const message = validated ? issues[key] : undefined;
                const help =
                  field.type === "array"
                    ? "Une valeur par ligne"
                    : key === "fetch_count"
                      ? "Entier positif, à partir de 1"
                      : "";
                const attrs = {
                  id: key,
                  name: key,
                  value: values[key] ?? "",
                  "aria-invalid": message
                    ? ("true" as const)
                    : ("false" as const),
                  "aria-describedby":
                    [help && key + "-help", message && key + "-error"]
                      .filter(Boolean)
                      .join(" ") || undefined,
                  ref: (el: HTMLElement | null) => {
                    controls.current[key] = el;
                  },
                };
                return (
                  <div className="campaign-field" key={key}>
                    <label htmlFor={key}>{label}</label>
                    {direction(label) && <small>{direction(label)}</small>}
                    {field.enum ? (
                      <select
                        className="ev-select"
                        {...attrs}
                        onChange={(e) => change(key, e.currentTarget.value)}
                      >
                        <option value="">Sans limite</option>
                        {field.enum.map((v) => (
                          <option key={v}>{v}</option>
                        ))}
                      </select>
                    ) : field.type === "array" ? (
                      <textarea
                        className="ev-textarea"
                        {...attrs}
                        rows={2}
                        onInput={(e) => change(key, e.currentTarget.value)}
                      />
                    ) : (
                      <input
                        className="ev-input"
                        {...attrs}
                        type={key === "fetch_count" ? "number" : "text"}
                        required={key === "fetch_count"}
                        min={key === "fetch_count" ? 1 : undefined}
                        max={
                          key === "fetch_count"
                            ? Number.MAX_SAFE_INTEGER
                            : undefined
                        }
                        step={key === "fetch_count" ? 1 : undefined}
                        onInput={(e) => change(key, e.currentTarget.value)}
                      />
                    )}
                    {help && <small id={key + "-help"}>{help}</small>}
                    {message && (
                      <small id={key + "-error"} role="alert">
                        Erreur · {message}
                      </small>
                    )}
                  </div>
                );
              })}
            </div>
          </fieldset>
        ))}
        {result?.code && (
          <p
            role="alert"
            className={
              refused
                ? "ev-alert ev-alert-error ev-alert-soft"
                : "ev-alert campaign-unknown"
            }
          >
            {refused
              ? "Échec au lancement · Admission refusée. " +
                (result.reason ?? "Le service a refusé la demande.")
              : "Lancement à vérifier · Admission à confirmer. Réessayez le lancement de cette demande."}
          </p>
        )}
        <div className="campaign-actions">
          {!refused && (
            <button
              type="submit"
              className="ev-btn ev-btn-primary"
              id="launch-campaign"
              disabled={busy}
              aria-live="polite"
              onClick={() => void send()}
            >
              {busy
                ? "Lancement en cours…"
                : result
                  ? "Réessayer le lancement"
                  : "Lancer la campagne"}
            </button>
          )}
          {onBack && (
            <button
              type="button"
              className="ev-btn ev-btn-ghost campaign-quiet"
              disabled={busy}
              onClick={onBack}
            >
              Retour à l’historique
            </button>
          )}
        </div>
      </form>
    </div>
  );
}
