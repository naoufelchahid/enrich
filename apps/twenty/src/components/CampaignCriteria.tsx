import { defineFrontComponent } from "twenty-sdk/define";
import { CampaignRecord } from "./CampaignDetailView";

function RecordCriteria() {
  return <CampaignRecord initialView="fiche" />;
}

export const CRITERIA_COMPONENT = "3ede23ce-d715-47e4-8afc-45e0aaa054ed";
export default defineFrontComponent({
  universalIdentifier: CRITERIA_COMPONENT,
  name: "Critères de la campagne",
  component: RecordCriteria,
});
