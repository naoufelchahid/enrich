import { defineField, FieldType, STANDARD_OBJECT } from "twenty-sdk/define";

// Keep the original snapshot for historical records and explicit backfill.
// The visible source columns have individual SDK definitions under apify/company/.
export default defineField({
  universalIdentifier: "bf9e2743-85eb-421c-bf6b-32849ff79ccd",
  objectUniversalIdentifier: STANDARD_OBJECT.company.universalIdentifier,
  name: "sectorCompanySource",
  label: "Données source de prospection",
  type: FieldType.RAW_JSON,
  isNullable: true,
});
