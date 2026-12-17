import { defineField, FieldType, STANDARD_OBJECT } from "twenty-sdk/define";

export default defineField({
  universalIdentifier: "97c96b67-c9b3-5809-929a-967559454476",
  objectUniversalIdentifier: STANDARD_OBJECT.company.universalIdentifier,
  name: "apifyCompanyLinkedinUid",
  label: "company_linkedin_uid",
  type: FieldType.TEXT,
  isNullable: true,
});
