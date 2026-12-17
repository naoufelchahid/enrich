import { defineField, FieldType, STANDARD_OBJECT } from "twenty-sdk/define";

export default defineField({
  universalIdentifier: "af744e25-9d47-56eb-a67c-85b10abae618",
  objectUniversalIdentifier: STANDARD_OBJECT.company.universalIdentifier,
  name: "apifyCompanyState",
  label: "company_state",
  type: FieldType.TEXT,
  isNullable: true,
});
