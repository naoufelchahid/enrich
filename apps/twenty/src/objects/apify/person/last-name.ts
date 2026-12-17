import { defineField, FieldType, STANDARD_OBJECT } from "twenty-sdk/define";

export default defineField({
  universalIdentifier: "9a160fb8-8635-58c9-913c-da641948f61e",
  objectUniversalIdentifier: STANDARD_OBJECT.person.universalIdentifier,
  name: "apifyLastName",
  label: "last_name",
  type: FieldType.TEXT,
  isNullable: true,
});
