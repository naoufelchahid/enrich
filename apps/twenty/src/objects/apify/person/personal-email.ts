import { defineField, FieldType, STANDARD_OBJECT } from "twenty-sdk/define";

export default defineField({
  universalIdentifier: "90016821-43bd-5aa3-bf3d-bb0928a68e9d",
  objectUniversalIdentifier: STANDARD_OBJECT.person.universalIdentifier,
  name: "apifyPersonalEmail",
  label: "personal_email",
  type: FieldType.TEXT,
  isNullable: true,
});
