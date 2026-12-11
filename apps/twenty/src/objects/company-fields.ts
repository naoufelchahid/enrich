import { defineField, FieldType, STANDARD_OBJECT } from "twenty-sdk/define";

export default defineField({
  universalIdentifier: "bf9e2743-85eb-421c-bf6b-32849ff79ccd",
  objectUniversalIdentifier: STANDARD_OBJECT.company.universalIdentifier,
  name: "sectorCompanySource",
  label: "Données source de prospection",
  type: FieldType.RAW_JSON,
  isNullable: true,
});
