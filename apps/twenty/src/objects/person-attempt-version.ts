import {
  defineField,
  FieldType,
  STANDARD_OBJECT,
  NumberDataType,
} from "twenty-sdk/define";

export default defineField({
  universalIdentifier: "33b4f31f-7c6b-50d9-801f-80506a18828e",
  objectUniversalIdentifier: STANDARD_OBJECT.person.universalIdentifier,
  name: "sectorAttemptVersion",
  label: "Version du suivi",
  type: FieldType.NUMBER,
  defaultValue: 0,
  universalSettings: { dataType: NumberDataType.INT },
});
