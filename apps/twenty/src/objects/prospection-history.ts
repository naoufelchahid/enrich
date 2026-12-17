import { defineField, FieldType, STANDARD_OBJECT } from "twenty-sdk/define";
export default defineField({
  universalIdentifier: "6c93b343-a3f1-40bb-927d-d5508186de07",
  objectUniversalIdentifier: STANDARD_OBJECT.person.universalIdentifier,
  name: "prospectionHistory",
  label: "Historique de prospection",
  type: FieldType.RAW_JSON,
  isNullable: true,
});
