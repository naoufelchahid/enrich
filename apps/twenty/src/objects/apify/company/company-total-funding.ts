import { defineField, FieldType, STANDARD_OBJECT } from "twenty-sdk/define";

export default defineField({
  universalIdentifier: "035b67e2-580b-5f42-924b-99f1c115fe94",
  objectUniversalIdentifier: STANDARD_OBJECT.company.universalIdentifier,
  name: "apifyCompanyTotalFunding",
  label: "company_total_funding",
  type: FieldType.TEXT,
  isNullable: true,
});
