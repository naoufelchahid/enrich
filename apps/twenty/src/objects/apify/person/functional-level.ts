import { defineField, FieldType, STANDARD_OBJECT } from "twenty-sdk/define";

export default defineField({
  universalIdentifier: "92278f36-ed4f-5e0e-b582-187eaf27a508",
  objectUniversalIdentifier: STANDARD_OBJECT.person.universalIdentifier,
  name: "apifyFunctionalLevel",
  label: "functional_level",
  type: FieldType.TEXT,
  isNullable: true,
});
