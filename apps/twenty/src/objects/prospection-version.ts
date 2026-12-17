import {
  defineField,
  FieldType,
  STANDARD_OBJECT,
  NumberDataType,
} from "twenty-sdk/define";
export default defineField({
  universalIdentifier: "5212085f-d7ce-4872-8a7c-5e0a33298538",
  objectUniversalIdentifier: STANDARD_OBJECT.person.universalIdentifier,
  name: "prospectionVersion",
  label: "Version de sélection",
  type: FieldType.NUMBER,
  defaultValue: 0,
  universalSettings: { dataType: NumberDataType.INT },
});
