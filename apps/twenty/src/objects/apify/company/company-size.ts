import { defineField, FieldType, STANDARD_OBJECT } from "twenty-sdk/define";

export default defineField({
  universalIdentifier: "d1fad6ae-6253-524b-9b55-a2b4d7484b06",
  objectUniversalIdentifier: STANDARD_OBJECT.company.universalIdentifier,
  name: "apifyCompanySize",
  label: "company_size",
  type: FieldType.TEXT,
  isNullable: true,
});
