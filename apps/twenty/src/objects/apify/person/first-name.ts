import { defineField, FieldType, STANDARD_OBJECT } from "twenty-sdk/define";

export default defineField({
  universalIdentifier: "11c20f13-fc2e-56f7-936d-1c757ea29284",
  objectUniversalIdentifier: STANDARD_OBJECT.person.universalIdentifier,
  name: "apifyFirstName",
  label: "first_name",
  type: FieldType.TEXT,
  isNullable: true,
});
