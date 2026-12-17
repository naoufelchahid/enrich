import { defineField, FieldType, STANDARD_OBJECT } from "twenty-sdk/define";

export default defineField({
  universalIdentifier: "dcb685b4-ac22-5d91-9895-4d44f9eb97ea",
  objectUniversalIdentifier: STANDARD_OBJECT.person.universalIdentifier,
  name: "apifyCountry",
  label: "country",
  type: FieldType.TEXT,
  isNullable: true,
});
