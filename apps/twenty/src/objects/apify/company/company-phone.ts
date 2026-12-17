import { defineField, FieldType, STANDARD_OBJECT } from "twenty-sdk/define";

export default defineField({
  universalIdentifier: "40890cac-fc90-5c2b-9a43-8f85ab2ff11d",
  objectUniversalIdentifier: STANDARD_OBJECT.company.universalIdentifier,
  name: "apifyCompanyPhone",
  label: "company_phone",
  type: FieldType.TEXT,
  isNullable: true,
});
