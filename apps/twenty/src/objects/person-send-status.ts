import { defineField, FieldType, STANDARD_OBJECT } from "twenty-sdk/define";

export default defineField({
  universalIdentifier: "190cd566-4578-5ee5-a24e-67ab05371efb",
  objectUniversalIdentifier: STANDARD_OBJECT.person.universalIdentifier,
  name: "sectorSendStatus",
  label: "Dernier essai",
  type: FieldType.SELECT,
  defaultValue: "'PENDING'",
  options: [
    {
      id: "2ddf0a6b-5b17-5ebb-9d43-9b3badf2e7c5",
      value: "PENDING",
      label: "À envoyer",
      color: "gray",
      position: 0,
    },
    {
      id: "2992dcf8-327d-54e7-a741-4ba238e70c81",
      value: "SENT",
      label: "Envoyé",
      color: "green",
      position: 1,
    },
    {
      id: "527e8de3-b78b-562a-8c7a-3c33640767ba",
      value: "FAILED",
      label: "Échec",
      color: "red",
      position: 2,
    },
  ],
});
