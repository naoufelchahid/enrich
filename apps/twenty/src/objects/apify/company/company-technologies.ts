import { defineField, FieldType, STANDARD_OBJECT } from "twenty-sdk/define";

export default defineField({
  universalIdentifier: "630022d0-40b7-581e-9c47-c352c8d0f9c3",
  objectUniversalIdentifier: STANDARD_OBJECT.company.universalIdentifier,
  name: "apifyCompanyTechnologies",
  label: "company_technologies",
  type: FieldType.TEXT,
  isNullable: true,
});
