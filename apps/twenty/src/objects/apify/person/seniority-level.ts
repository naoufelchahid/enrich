import { defineField, FieldType, STANDARD_OBJECT } from "twenty-sdk/define";

export default defineField({
  universalIdentifier: "85b9f84f-081d-5f69-80b9-923dc38fbd17",
  objectUniversalIdentifier: STANDARD_OBJECT.person.universalIdentifier,
  name: "apifySeniorityLevel",
  label: "seniority_level",
  type: FieldType.TEXT,
  isNullable: true,
});
