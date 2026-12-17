import { defineField, FieldType, STANDARD_OBJECT } from "twenty-sdk/define";

export default defineField({
  universalIdentifier: "eaa6ff7b-741d-51b4-bc3f-0c8c0a26b8ee",
  objectUniversalIdentifier: STANDARD_OBJECT.company.universalIdentifier,
  name: "apifyCompanyCountry",
  label: "company_country",
  type: FieldType.TEXT,
  isNullable: true,
});
