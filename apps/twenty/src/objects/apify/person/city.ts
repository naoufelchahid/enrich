import { defineField, FieldType, STANDARD_OBJECT } from "twenty-sdk/define";

export default defineField({
  universalIdentifier: "395fdbb3-06e9-5a8a-a149-7ec585a53a94",
  objectUniversalIdentifier: STANDARD_OBJECT.person.universalIdentifier,
  name: "apifyCity",
  label: "city",
  type: FieldType.TEXT,
  isNullable: true,
});
