import { defineField, FieldType, STANDARD_OBJECT } from "twenty-sdk/define";

export default defineField({
  universalIdentifier: "888e6821-8c6a-59c3-8bb8-2441686e2d72",
  objectUniversalIdentifier: STANDARD_OBJECT.company.universalIdentifier,
  name: "apifyCompanyStreetAddress",
  label: "company_street_address",
  type: FieldType.TEXT,
  isNullable: true,
});
