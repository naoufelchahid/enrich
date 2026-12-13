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
