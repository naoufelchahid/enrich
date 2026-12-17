import { defineField, FieldType, STANDARD_OBJECT } from "twenty-sdk/define";

export default defineField({
  universalIdentifier: "04563a2a-d4be-5d73-9bbe-d2ef7f051833",
  objectUniversalIdentifier: STANDARD_OBJECT.company.universalIdentifier,
  name: "sectorCompanySize",
  label: "Taille de l’entreprise",
  type: FieldType.TEXT,
  isNullable: true,
});
