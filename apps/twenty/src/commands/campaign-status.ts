import { defineCommandMenuItem } from "twenty-sdk/define";
import { RECORD_COMPONENT } from "../components/CampaignRecord";
import { CAMPAIGN_OBJECT } from "../objects/campaign";

export default defineCommandMenuItem({
  universalIdentifier: "d40c9672-83a9-4459-b3c3-e6fcbc9679dd",
  label: "Suivre ou relancer la campagne",
  shortLabel: "Suivi",
  isPinned: true,
  availabilityType: "RECORD_SELECTION",
  availabilityObjectUniversalIdentifier: CAMPAIGN_OBJECT,
  frontComponentUniversalIdentifier: RECORD_COMPONENT,
});
