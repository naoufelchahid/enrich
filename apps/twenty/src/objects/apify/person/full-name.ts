import { defineField, FieldType, STANDARD_OBJECT } from "twenty-sdk/define";

export default defineField({
  universalIdentifier: "5e67c80d-ea6a-5182-b9db-702f47c5d739",
  objectUniversalIdentifier: STANDARD_OBJECT.person.universalIdentifier,
  name: "apifyFullName",
  label: "full_name",
  type: FieldType.TEXT,
  isNullable: true,
});
