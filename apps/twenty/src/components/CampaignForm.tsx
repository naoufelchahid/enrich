import { useRef, useState } from "react";
import { fields, type Criteria } from "../criteria";
export type { Criteria } from "../criteria";
export const groups = [
  [
    "Recherche",
    { file_name: "Nom de la campagne", fetch_count: "Nombre de contacts" },
  ],
  [
    "Contact",
    {
      contact_job_title: "Postes à inclure",
      contact_not_job_title: "Postes à exclure",
      seniority_level: "Ancienneté",
      functional_level: "Fonctions",
      email_status: "Statuts e-mail",
    },
  ],
  [
    "Localisation",
    {
      contact_location: "Pays et régions à inclure",
      contact_not_location: "Pays et régions à exclure",
      contact_city: "Villes à inclure",
      contact_not_city: "Villes à exclure",
    },
  ],
  [
    "Entreprise",
    {
      company_industry: "Secteurs à inclure",
      company_not_industry: "Secteurs à exclure",
      company_domain: "Domaines",
      size: "Effectif",
      company_keywords: "Mots-clés à inclure",
      company_not_keywords: "Mots-clés à exclure",
      min_revenue: "Revenu minimum",
      max_revenue: "Revenu maximum",
      funding: "Financement",
    },
  ],
] as const;

export function CampaignForm({
  submit,
}: {
  submit: (criteria: Criteria) => Promise<void>;
}) {
  const [busy, setBusy] = useState(false);
  const sending = useRef(false);
  const [filter, setFilter] = useState<Record<string, string>>({});
  const [error, setError] = useState("");

  const [values, setValues] = useState<Record<string, string>>({
    file_name: "Prospects",
    fetch_count: "100",
  });
  const [choices, setChoices] = useState<Record<string, string[]>>({});
  const [errors, setErrors] = useState<Record<string, string>>({});
  function change(key: string, value: string) {
    setValues((previous) => ({ ...previous, [key]: value }));
    setErrors({});
  }
  async function send() {
    if (sending.current) return;
    const criteria: Criteria = {};
    for (const [key, field] of Object.entries(fields)) {
      const raw = values[key] ?? "";
      if (field.type === "array")
        criteria[key] = field.items?.enum
          ? (choices[key] ?? [])
          : raw.split("\n").filter((value) => value.trim());
      else if (field.type === "integer") criteria[key] = Number(raw);
      else if (raw) criteria[key] = raw;
    }
    const issues: Record<string, string> = {};
    if (
      !Number.isSafeInteger(criteria.fetch_count) ||
      Number(criteria.fetch_count) < 1
    )
      issues.fetch_count = "Saisissez un nombre entier positif.";
    const bounds = fields.min_revenue.enum!;
    if (
      criteria.min_revenue &&
      criteria.max_revenue &&
      bounds.indexOf(String(criteria.min_revenue)) >
        bounds.indexOf(String(criteria.max_revenue))
    )
      issues.max_revenue = "Le maximum doit être supérieur ou égal au minimum.";
    setErrors(issues);
    if (Object.keys(issues).length) return;
    if (!criteria.file_name) criteria.file_name = "Prospects";
    sending.current = true;
    setBusy(true);
    setError("");
    try {
      await submit(criteria);
    } catch {
      setError("Lancement à vérifier. Réessayez avec cette demande.");
    } finally {
      sending.current = false;
      setBusy(false);
    }
  }
  return (
    <section aria-label="Critères de recherche">
      {groups.map(([group, labels]) => (
        <fieldset key={group}>
          <legend>{group}</legend>
          {Object.entries(labels).map(([key, label]) => {
            const field = fields[key];
            const message = errors[key];
            const attributes = {
              id: key,
              name: key,
              "aria-invalid": !!message,
              "aria-describedby": message ? key + "-error" : undefined,
            };
            const options = field.items?.enum;
            if (options)
              return (
                <details key={key}>
                  <summary>
                    {label} ({choices[key]?.length ?? 0})
                  </summary>
                  {options.length > 20 && (
                    <label>
                      Filtrer les secteurs
                      <input
                        type="search"
                        value={filter[key] ?? ""}
                        onChange={(event) => {
                          const term = event.target.value;
                          setFilter((prev) => ({ ...prev, [key]: term }));
                        }}
                      />
                    </label>
                  )}
                  {options
                    .filter((option) =>
                      option
                        .toLowerCase()
                        .includes((filter[key] ?? "").toLowerCase()),
                    )
                    .map((option) => (
                      <label
                        key={option}
                        style={{ display: "block", padding: 4 }}
                      >
                        <input
                          type="checkbox"
                          checked={choices[key]?.includes(option) ?? false}
                          onChange={(event) => {
                            const checked = event.target.checked;
                            setChoices((prev) => ({
                              ...prev,
                              [key]: checked
                                ? [...(prev[key] ?? []), option]
                                : (prev[key] ?? []).filter((x) => x !== option),
                            }));
                          }}
                        />
                        {option}
                      </label>
                    ))}
                </details>
              );
            return (
              <div
                key={key}
                style={{ display: "grid", gap: 4, marginBlock: 12 }}
              >
                <label htmlFor={key}>{label}</label>
                {field.enum ? (
                  <select
                    {...attributes}
                    value={values[key] ?? ""}
                    onChange={(e) => change(key, e.target.value)}
                  >
                    <option value="">Sans limite</option>
                    {field.enum.map((v) => (
                      <option key={v}>{v}</option>
                    ))}
                  </select>
                ) : field.type === "array" ? (
                  <textarea
                    {...attributes}
                    aria-label={label + " (une valeur par ligne)"}
                    placeholder="Une valeur par ligne"
                    rows={2}
                    value={values[key] ?? ""}
                    onChange={(e) => change(key, e.target.value)}
                  />
                ) : (
                  <input
                    {...attributes}
                    type={key === "fetch_count" ? "number" : "text"}
                    min={key === "fetch_count" ? 1 : undefined}
                    value={values[key] ?? ""}
                    onChange={(e) => change(key, e.target.value)}
                  />
                )}
                {message && (
                  <small id={key + "-error"} role="alert">
                    {message}
                  </small>
                )}
              </div>
            );
          })}
        </fieldset>
      ))}
      {error && <p role="alert">{error}</p>}
      <button type="button" disabled={busy} onClick={() => void send()}>
        {busy ? "Lancement en cours…" : "Lancer la campagne"}
      </button>
    </section>
  );
}
