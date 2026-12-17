import { defineField, FieldType, STANDARD_OBJECT } from "twenty-sdk/define";

export default defineField({
  universalIdentifier: "7c2cafbf-124e-5e88-abe5-59b0973027b7",
  objectUniversalIdentifier: STANDARD_OBJECT.person.universalIdentifier,
  name: "apifyState",
  label: "state",
  type: FieldType.TEXT,
  isNullable: true,
});
