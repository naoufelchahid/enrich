import { defineCommandMenuItem, STANDARD_OBJECT } from "twenty-sdk/define";

export default defineCommandMenuItem({
  universalIdentifier: "010ae4e3-5fb8-521e-9791-a1d1d466e29c",
  label: "Prévisualiser le rattrapage",
  shortLabel: "Prévisualiser le rattrapage",
  isPinned: true,
  availabilityType: "RECORD_SELECTION",
  availabilityObjectUniversalIdentifier:
    STANDARD_OBJECT.company.universalIdentifier,
  frontComponentUniversalIdentifier: "89d9698d-2954-55cc-92db-3599a9bfc5fe",
});
