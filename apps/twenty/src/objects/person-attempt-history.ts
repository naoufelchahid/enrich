import { defineField, FieldType, STANDARD_OBJECT } from "twenty-sdk/define";

export default defineField({
  universalIdentifier: "46eceb9f-032b-5426-9f3f-b949bb560473",
  objectUniversalIdentifier: STANDARD_OBJECT.person.universalIdentifier,
  name: "sectorAttempts",
  label: "Essais consignés",
  type: FieldType.RAW_JSON,
  isNullable: true,
});
