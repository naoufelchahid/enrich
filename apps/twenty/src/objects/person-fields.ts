import { defineField, FieldType, STANDARD_OBJECT } from "twenty-sdk/define";

export default defineField({
  universalIdentifier: "ffb87298-cf74-44cf-bb86-974444ae1c7e",
  objectUniversalIdentifier: STANDARD_OBJECT.person.universalIdentifier,
  name: "sectorPersonSource",
  label: "Données source de prospection",
  type: FieldType.RAW_JSON,
  isNullable: true,
});
