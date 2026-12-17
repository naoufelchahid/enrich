import { defineField, FieldType, STANDARD_OBJECT } from "twenty-sdk/define";

export default defineField({
  universalIdentifier: "cfc9a17c-4a33-5aac-8639-3c7aba1936de",
  objectUniversalIdentifier: STANDARD_OBJECT.person.universalIdentifier,
  name: "apifyMobileNumber",
  label: "mobile_number",
  type: FieldType.TEXT,
  isNullable: true,
});
