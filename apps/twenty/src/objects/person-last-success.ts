import { defineField, FieldType, STANDARD_OBJECT } from "twenty-sdk/define";

export default defineField({
  universalIdentifier: "74c454ff-ac5a-5af1-b0b3-4d59e04baf01",
  objectUniversalIdentifier: STANDARD_OBJECT.person.universalIdentifier,
  name: "sectorLastSuccess",
  label: "Dernier succès",
  type: FieldType.DATE_TIME,
  isNullable: true,
});
