import { defineField, FieldType, STANDARD_OBJECT } from "twenty-sdk/define";

export default defineField({
  universalIdentifier: "4e957192-352c-50c0-91f2-2bffdd42789a",
  objectUniversalIdentifier: STANDARD_OBJECT.company.universalIdentifier,
  name: "apifyKeywords",
  label: "keywords",
  type: FieldType.TEXT,
  isNullable: true,
});
