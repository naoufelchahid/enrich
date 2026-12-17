import { defineField, FieldType, STANDARD_OBJECT } from "twenty-sdk/define";

export default defineField({
  universalIdentifier: "6d144932-e7c1-55a3-8553-15d2ccc69005",
  objectUniversalIdentifier: STANDARD_OBJECT.company.universalIdentifier,
  name: "apifyIndustry",
  label: "industry",
  type: FieldType.TEXT,
  isNullable: true,
});
