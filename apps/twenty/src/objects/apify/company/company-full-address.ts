import { defineField, FieldType, STANDARD_OBJECT } from "twenty-sdk/define";

export default defineField({
  universalIdentifier: "ac842dc7-3c20-5194-bb0b-01ce84365bef",
  objectUniversalIdentifier: STANDARD_OBJECT.company.universalIdentifier,
  name: "apifyCompanyFullAddress",
  label: "company_full_address",
  type: FieldType.TEXT,
  isNullable: true,
});
