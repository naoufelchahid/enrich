import { defineField, FieldType, STANDARD_OBJECT } from "twenty-sdk/define";

export default defineField({
  universalIdentifier: "22d6e089-13d9-52dc-b52b-7179e246ae20",
  objectUniversalIdentifier: STANDARD_OBJECT.person.universalIdentifier,
  name: "apifyEmail",
  label: "email",
  type: FieldType.TEXT,
  isNullable: true,
});
