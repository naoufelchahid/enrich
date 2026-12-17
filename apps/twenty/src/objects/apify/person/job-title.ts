import { defineField, FieldType, STANDARD_OBJECT } from "twenty-sdk/define";

export default defineField({
  universalIdentifier: "3e49acf7-abd1-5e98-96d0-183b28dc3c16",
  objectUniversalIdentifier: STANDARD_OBJECT.person.universalIdentifier,
  name: "apifyJobTitle",
  label: "job_title",
  type: FieldType.TEXT,
  isNullable: true,
});
