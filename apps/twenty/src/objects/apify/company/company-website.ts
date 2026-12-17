import { defineField, FieldType, STANDARD_OBJECT } from "twenty-sdk/define";

export default defineField({
  universalIdentifier: "14b9f22f-4584-5711-b27d-1007c96b278f",
  objectUniversalIdentifier: STANDARD_OBJECT.company.universalIdentifier,
  name: "apifyCompanyWebsite",
  label: "company_website",
  type: FieldType.TEXT,
  isNullable: true,
});
