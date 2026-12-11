import { type ReactNode } from "react";
import { openRecord, type Campaign } from "./campaign-client";

function ratio(n?: number, d?: number) {
  if (n == null || d == null) return "En attente de données";
  const rate =
    d === 0
      ? "Non calculable"
      : ((100 * n) / d).toLocaleString("fr-FR", { maximumFractionDigits: 1 }) +
        " %";
  return `${n}/${d} (${rate})`;
}

function Measures({
  title,
  values,
}: {
  title: string;
  values: [string, ReactNode][];
}) {
  return (
    <section>
      <h2>{title}</h2>
      <dl
        style={{
          display: "grid",
          gap: 12,
          gridTemplateColumns:
            "repeat(auto-fit, minmax(min(100%, 12rem), 1fr))",
        }}
      >
        {values.map(([label, value]) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd style={{ margin: 0, fontWeight: 600 }}>
              {value ?? "En attente de données"}
            </dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

export function CampaignResults({ record }: { record: Campaign }) {
  const c = record.counters;
  if (!c) return <p>Aucun résultat confirmé.</p>;
  return (
    <>
      <Measures
        title="Qualité des contacts"
        values={[
          ["Bons contacts", ratio(c.good_contacts, c.rows)],
          [
            "Bons contacts avec LinkedIn",
            ratio(c.good_with_linkedin, c.good_contacts),
          ],
          ["Validation des e-mails", ratio(c.good_contacts, c.submitted)],
        ]}
      />
      {c.categories && (
        <Measures
          title="Verdicts des e-mails"
          values={Object.entries({
            ok: "Valides",
            catch_all: "Catch-all",
            unknown: "Inconnus",
            invalid: "Invalides",
            other: "Autres verdicts",
            unverified: "Non vérifiés",
          }).map(([k, label]) => [label, c.categories?.[k]])}
        />
      )}
      {c.coverage && (
        <Measures
          title="Couverture des données reçues"
          values={Object.entries({
            email: "E-mail principal",
            linkedin: "LinkedIn",
            job_title: "Poste",
            company_domain: "Domaine d’entreprise",
          }).map(([k, label]) => [label, ratio(c.coverage?.[k], c.rows)])}
        />
      )}
      <Measures
        title="Bilan d’import"
        values={[
          ["Lignes sans e-mail", c.missing_emails],
          ["Doublons du lot", c.batch_duplicates],
          ["Contacts préexistants", c.existing_contacts],
          ["Refus d’import", c.import_refusals],
          ["Contacts créés", c.created_people],
          ["Entreprises créées", c.created_companies],
          [
            "Créations avec LinkedIn",
            ratio(c.created_with_linkedin, c.created_people),
          ],
        ]}
      />
      {!!record.createdPeople?.length && (
        <section>
          <h2>Fiches des contacts créés</h2>
          <ul>
            {record.createdPeople.map((id) => (
              <li key={id}>
                <button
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
    </>
  );
}
