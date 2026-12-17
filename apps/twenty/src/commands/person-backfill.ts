import { defineCommandMenuItem, STANDARD_OBJECT } from "twenty-sdk/define";

export default defineCommandMenuItem({
  universalIdentifier: "a2f35529-8165-58ed-9bb9-c2e098a30d06",
  label: "Prévisualiser le rattrapage",
  shortLabel: "Prévisualiser le rattrapage",
  isPinned: true,
  availabilityType: "RECORD_SELECTION",
  availabilityObjectUniversalIdentifier:
    STANDARD_OBJECT.person.universalIdentifier,
  frontComponentUniversalIdentifier: "7c49a3d1-f08f-5163-a4cc-7cc4de393ac5",
});
