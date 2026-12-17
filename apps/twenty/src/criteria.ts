import schema from "../../../prompt documentation /001/apify-leads-finder-input.schema.json";

export type Criteria = Record<string, string | number | string[]>;
type Field = {
  type: string;
  enum?: string[];
  items?: { type: string; enum?: string[] };
};
export const fields: Record<string, Field> = schema.properties;

export function effectiveCriteria(input: unknown): Criteria {
  if (!input || typeof input !== "object" || Array.isArray(input))
    throw new Error("criteria");
  const values = input as Record<string, unknown>;
  for (const key of Object.keys(values))
    if (!Object.hasOwn(fields, key)) throw new Error(key);
  const effective: Criteria = {};
  for (const [key, field] of Object.entries(fields)) {
    let value = values[key];
    if (field.type === "array") {
      if (value === undefined) value = [];
      if (
        !Array.isArray(value) ||
        value.some(
          (x) =>
            typeof x !== "string" ||
            (field.items?.enum && !field.items.enum.includes(x)),
        )
      )
        throw new Error(key);
      effective[key] = [...value];
    } else if (key === "fetch_count") {
      if (value === undefined) value = 100;
      if (
        typeof value !== "number" ||
        !Number.isSafeInteger(value) ||
        value < 1
      )
        throw new Error(key);
      effective[key] = value;
    } else {
      if (key === "file_name" && value === undefined) value = "Prospects";
      if (field.enum && (value == null || value === "")) continue;
      if (
        typeof value !== "string" ||
        (field.enum && !field.enum.includes(value))
      )
        throw new Error(key);
      effective[key] = value;
    }
  }
  const bounds = fields.min_revenue.enum!;
  if (
    effective.min_revenue &&
    effective.max_revenue &&
    bounds.indexOf(String(effective.min_revenue)) >
      bounds.indexOf(String(effective.max_revenue))
  )
    throw new Error("max_revenue");
  return effective;
}

export function sameCriteria(a: Criteria, b: Criteria) {
  function canonical(input: Criteria) {
    return JSON.stringify(
      Object.entries(effectiveCriteria(input)).map(([key, v]) => [
        key,
        Array.isArray(v) ? [...new Set(v)].sort() : v,
      ]),
    );
  }
  return canonical(a) === canonical(b);
}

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

export function direction(label: string) {
  if (label.endsWith("à inclure")) return "+ À inclure";
  if (label.endsWith("à exclure")) return "− À exclure";
  return "";
}
