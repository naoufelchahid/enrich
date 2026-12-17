import { defineField, FieldType, STANDARD_OBJECT } from "twenty-sdk/define";

export default defineField({
  universalIdentifier: "4218b253-270e-5def-bc44-84eea409d2ad",
  objectUniversalIdentifier: STANDARD_OBJECT.company.universalIdentifier,
  name: "apifyCompanyDescription",
  label: "company_description",
  type: FieldType.TEXT,
  isNullable: true,
});
