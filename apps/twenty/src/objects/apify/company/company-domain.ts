import { defineField, FieldType, STANDARD_OBJECT } from "twenty-sdk/define";

export default defineField({
  universalIdentifier: "85f0a842-64f6-572f-a83c-80581b9af1a3",
  objectUniversalIdentifier: STANDARD_OBJECT.company.universalIdentifier,
  name: "apifyCompanyDomain",
  label: "company_domain",
  type: FieldType.TEXT,
  isNullable: true,
});
