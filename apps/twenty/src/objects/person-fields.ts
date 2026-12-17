import { defineField, FieldType, STANDARD_OBJECT } from "twenty-sdk/define";

// Keep the original snapshot for historical records and explicit backfill.
// The visible source columns have individual SDK definitions under apify/person/.
export default defineField({
  universalIdentifier: "ffb87298-cf74-44cf-bb86-974444ae1c7e",
  objectUniversalIdentifier: STANDARD_OBJECT.person.universalIdentifier,
  name: "sectorPersonSource",
  label: "Données source de prospection",
  type: FieldType.RAW_JSON,
  isNullable: true,
});
