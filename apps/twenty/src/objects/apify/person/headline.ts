import { defineField, FieldType, STANDARD_OBJECT } from "twenty-sdk/define";

export default defineField({
  universalIdentifier: "c23c591e-cae9-5985-a808-46fb84af9631",
  objectUniversalIdentifier: STANDARD_OBJECT.person.universalIdentifier,
  name: "apifyHeadline",
  label: "headline",
  type: FieldType.TEXT,
  isNullable: true,
});
