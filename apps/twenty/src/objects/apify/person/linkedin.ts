import { defineField, FieldType, STANDARD_OBJECT } from "twenty-sdk/define";

export default defineField({
  universalIdentifier: "2113023c-837c-52c9-a2ed-e05bcb5921c3",
  objectUniversalIdentifier: STANDARD_OBJECT.person.universalIdentifier,
  name: "apifyLinkedin",
  label: "linkedin",
  type: FieldType.TEXT,
  isNullable: true,
});
