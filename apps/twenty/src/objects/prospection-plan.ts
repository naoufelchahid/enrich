import { defineObject, FieldType } from "twenty-sdk/define";
export default defineObject({
  universalIdentifier: "1e704aee-1103-440a-b31e-b483a0baac12",
  nameSingular: "prospectionPlan",
  namePlural: "prospectionPlans",
  labelSingular: "Plan de prospection",
  labelPlural: "Plans de prospection",
  icon: "IconCalendar",
  isUICreatable: false,
  isUIEditable: false,
  labelIdentifierFieldMetadataUniversalIdentifier:
    "2c03fdbd-3a36-4602-a0ba-414565ceb339",
  fields: [
    {
      universalIdentifier: "2c03fdbd-3a36-4602-a0ba-414565ceb339",
      name: "name",
      label: "Expéditeur",
      type: FieldType.TEXT,
    },
    {
      universalIdentifier: "40bd1163-0064-44c5-8640-16f20caf0f3e",
      name: "configuration",
      label: "Plan versionné",
      type: FieldType.RAW_JSON,
      isNullable: true,
    },
  ],
});
