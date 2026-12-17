import { defineField, FieldType, STANDARD_OBJECT } from "twenty-sdk/define";

export default defineField({
  universalIdentifier: "3776025f-8020-59a2-9896-313aad12949e",
  objectUniversalIdentifier: STANDARD_OBJECT.company.universalIdentifier,
  name: "apifyCompanyName",
  label: "company_name",
  type: FieldType.TEXT,
  isNullable: true,
});
