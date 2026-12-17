import "./daisy.css";
import "./controls.css";
import { openRecord, type Campaign } from "./campaign-client";
import "./campaign-results.css";

type Measure = number | null | undefined;
type Part = [label: string, count: Measure, color: string];
const green = "#147A65";
const ochre = "#E2AC4E";
const pending = "En attente de données";
const format = new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 1 });
function difference(total: Measure, part: Measure) {
  return total == null || part == null ? undefined : total - part;
}
function rate(n: Measure, base: Measure) {
  if (n == null || base == null) return pending;
  return base === 0 ? "Non calculable" : format.format((100 * n) / base) + " %";
}
function ratio(n: Measure, base: Measure) {
  return n == null || base == null
    ? pending
    : `${n}/${base} (${rate(n, base)})`;
}

function Card({
  title,
  base,
  population,
  unit,
  parts,
}: {
  title: string;
  base: Measure;
  population: "reçus" | "avec e-mail";
  unit: string;
  parts: Part[];
}) {
  const main = parts[0][1];
  let offset = 0;
  const complete =
    base != null &&
    base > 0 &&
    parts.every(([, n]) => n != null && n >= 0) &&
    parts.reduce((sum, [, n]) => sum + (n ?? 0), 0) === base;
  const stops = complete
    ? parts.map(([, n, color]) => {
        const start = offset;
        offset += (100 * n!) / base;
        return `${color} ${start}% ${offset}%`;
      })
    : [];
  return (
    <section className="campaign-result-card">
      <h2>{title}</h2>
      <p>
        <strong>{base ?? pending}</strong> contacts {population} ·{" "}
        <strong>{main ?? pending}</strong> {unit}
      </p>
      <div className="campaign-distribution">
        {base === 0 ? (
          <p>
            Non calculable — aucun contact{" "}
            {population === "reçus" ? "reçu" : population}
          </p>
        ) : complete ? (
          <div
            aria-hidden="true"
            className="campaign-ring"
            style={{ background: `conic-gradient(${stops.join(",")})` }}
          />
        ) : (
          <p>{pending}</p>
        )}
        <ul aria-label={`Répartition sur les contacts ${population}`}>
          {parts.map(([label, n, color]) => (
            <li key={label}>
              <i aria-hidden="true" style={{ backgroundColor: color }} />
              <span>{label}</span>
              <span>{n ?? pending}</span>
              <span>{rate(n, base)}</span>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}

export function CampaignResults({ record }: { record: Campaign }) {
  const c = record.counters ?? {};
  const categories = c.categories;
  const verdicts: Part[] = [
    ["Valides", categories?.ok ?? c.good_contacts, green],
    ["Catch-all", categories?.catch_all, ochre],
    ["Invalides", categories?.invalid, "#C85C56"],
    ["Inconnus", categories?.unknown, "#8190AF"],
  ];
  if (categories?.other != null)
    verdicts.push(["Autres", categories.other, "#957DB0"]);
  if (categories?.unverified != null)
    verdicts.push(["Non vérifiés", categories.unverified, "#A8B8B0"]);
  const details = [
    [
      "Bons contacts avec LinkedIn / contacts valides",
      ratio(c.good_with_linkedin, c.good_contacts),
    ],
    [
      "Créations avec LinkedIn / contacts créés",
      ratio(c.created_with_linkedin, c.created_people),
    ],
    ["Contacts créés", c.created_people],
    ["Entreprises créées", c.created_companies],
    ["Contacts préexistants", c.existing_contacts],
    ["Doublons du lot", c.batch_duplicates],
    ["Refus d’import", c.import_refusals],
    ["Opérations incertaines", c.uncertain_operations],
    [
      "Contacts restant à traiter",
      c.remaining === undefined
        ? record.importRecovery?.remaining
        : c.remaining,
    ],
  ] as const;
  return (
    <div className="campaign-module campaign-results">
      <p>
        {["failed", "succeeded", "partial"].includes(record.campaignState ?? "")
          ? "Bilan clos"
          : "Bilan provisoire"}
      </p>
      <div className="campaign-result-grid">
        <Card
          title="Taux de contacts exploitables"
          base={c.rows}
          population="reçus"
          unit="avec e-mail valide"
          parts={[
            ["Valides", c.good_contacts, green],
            [
              "Avec e-mail non validé",
              difference(c.submitted, c.good_contacts),
              ochre,
            ],
            [
              "Sans e-mail",
              c.missing_emails ?? difference(c.rows, c.submitted),
              "#ACB8B4",
            ],
          ]}
        />
        <Card
          title="Bilan d’import"
          base={c.rows}
          population="reçus"
          unit="importés"
          parts={[
            ["Créations confirmées", c.created_people, green],
            [
              "Sans nouvelle fiche",
              difference(c.rows, c.created_people),
              "#D1DAD5",
            ],
          ]}
        />
        <Card
          title="Couverture e-mail"
          base={c.submitted}
          population="avec e-mail"
          unit="valides"
          parts={verdicts}
        />
      </div>
      <h2>Détails de qualification et d’import</h2>
      <dl>
        {details.map(([label, value]) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd>{value ?? pending}</dd>
          </div>
        ))}
      </dl>
      {record.retentionState && <p>Archive brute · {record.retentionState}</p>}
      {!!record.createdPeople?.length && (
        <section>
          <h2>Fiches des contacts créés</h2>
          <ul>
            {record.createdPeople.map((id) => (
              <li key={id}>
                <button
                  className="ev-btn"
                  aria-label={"Ouvrir le contact " + id}
                  onClick={() => void openRecord(id, "person")}
                >
                  Contact {id}
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
