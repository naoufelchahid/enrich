import { defineField, FieldType, STANDARD_OBJECT } from "twenty-sdk/define";

export default defineField({
  universalIdentifier: "822d03c4-adef-5cd5-bc1a-25966bafd342",
  objectUniversalIdentifier: STANDARD_OBJECT.company.universalIdentifier,
  name: "apifyCompanyPostalCode",
  label: "company_postal_code",
  type: FieldType.TEXT,
  isNullable: true,
});
