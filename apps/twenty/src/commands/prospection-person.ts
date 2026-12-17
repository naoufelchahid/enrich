import { defineCommandMenuItem, STANDARD_OBJECT } from "twenty-sdk/define";
export default defineCommandMenuItem({
  universalIdentifier: "d651776a-8a13-4f9c-bdae-6c3e34ec7cfc",
  label: "Prospection de la personne",
  shortLabel: "Prospection",
  isPinned: true,
  availabilityType: "RECORD_SELECTION",
  availabilityObjectUniversalIdentifier:
    STANDARD_OBJECT.person.universalIdentifier,
  frontComponentUniversalIdentifier: "0d245957-adc1-49ac-a8ed-65f5581d2f53",
});
