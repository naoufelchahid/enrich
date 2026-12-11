import { defineField, FieldType, STANDARD_OBJECT } from "twenty-sdk/define";

export default defineField({
  universalIdentifier: "60e0919a-20fa-43fa-81fb-4bb6e5d1bacc",
  objectUniversalIdentifier: STANDARD_OBJECT.company.universalIdentifier,
  name: "sectorLinkedinUid",
  label: "Identifiant LinkedIn de l’entreprise",
  type: FieldType.TEXT,
  isNullable: true,
});
