import { defineFrontComponent } from "twenty-sdk/define";
import { CampaignRecord } from "./CampaignDetailView";
export const RECORD_COMPONENT = "b8045712-b2ac-4877-b65d-94acef34570d";
export default defineFrontComponent({
  universalIdentifier: RECORD_COMPONENT,
  name: "Fiche campagne",
  component: CampaignRecord,
});
