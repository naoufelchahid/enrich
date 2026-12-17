import { defineField, FieldType, STANDARD_OBJECT } from "twenty-sdk/define";

export default defineField({
  universalIdentifier: "62760fbe-c7b9-53f9-977e-b545728e23f0",
  objectUniversalIdentifier: STANDARD_OBJECT.company.universalIdentifier,
  name: "apifyCompanyFoundedYear",
  label: "company_founded_year",
  type: FieldType.TEXT,
  isNullable: true,
});
