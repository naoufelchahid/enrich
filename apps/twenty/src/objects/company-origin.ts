import {
  defineField,
  FieldType,
  STANDARD_OBJECT,
  RelationType,
  OnDeleteAction,
} from "twenty-sdk/define";
import { CAMPAIGN_OBJECT } from "./campaign";

export default defineField({
  universalIdentifier: "f1975504-eb7a-5151-af84-019a70ee0682",
  objectUniversalIdentifier: STANDARD_OBJECT.company.universalIdentifier,
  name: "sectorOrigin",
  label: "Campagne d’origine",
  type: FieldType.RELATION,
  isNullable: true,
  relationTargetObjectMetadataUniversalIdentifier: CAMPAIGN_OBJECT,
  relationTargetFieldMetadataUniversalIdentifier:
    "fa4b2b28-01a7-58ae-965a-ab35b3fc0199",
  universalSettings: {
    relationType: RelationType.MANY_TO_ONE,
    joinColumnName: "sectorOriginId",
    onDelete: OnDeleteAction.SET_NULL,
  },
});
