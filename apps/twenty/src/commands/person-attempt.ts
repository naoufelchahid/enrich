import { defineCommandMenuItem, STANDARD_OBJECT } from "twenty-sdk/define";

export default defineCommandMenuItem({
  universalIdentifier: "55827d44-9a9c-5826-848b-48f7e441ce1a",
  label: "Consigner un essai d’envoi",
  shortLabel: "Consigner un essai d’envoi",
  isPinned: true,
  availabilityType: "RECORD_SELECTION",
  availabilityObjectUniversalIdentifier:
    STANDARD_OBJECT.person.universalIdentifier,
  frontComponentUniversalIdentifier: "209d3e78-fd40-5e60-99f7-2f6fba23e97d",
});
