import { defineField, FieldType, STANDARD_OBJECT } from "twenty-sdk/define";

export default defineField({
  universalIdentifier: "45908613-03b8-5402-b26a-5101b2e1add5",
  objectUniversalIdentifier: STANDARD_OBJECT.company.universalIdentifier,
  name: "apifyCompanyCity",
  label: "company_city",
  type: FieldType.TEXT,
  isNullable: true,
});
