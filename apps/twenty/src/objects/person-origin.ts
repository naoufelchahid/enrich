import {
  defineField,
  FieldType,
  STANDARD_OBJECT,
  RelationType,
  OnDeleteAction,
} from "twenty-sdk/define";
import { CAMPAIGN_OBJECT } from "./campaign";

export default defineField({
  universalIdentifier: "21863e61-9e12-5620-a90c-70039f2a4f2d",
  objectUniversalIdentifier: STANDARD_OBJECT.person.universalIdentifier,
  name: "sectorOrigin",
  label: "Campagne d’origine",
  type: FieldType.RELATION,
  isNullable: true,
  relationTargetObjectMetadataUniversalIdentifier: CAMPAIGN_OBJECT,
  relationTargetFieldMetadataUniversalIdentifier:
    "326f3d82-f006-56b1-8ebe-619d7f995925",
  universalSettings: {
    relationType: RelationType.MANY_TO_ONE,
    joinColumnName: "sectorOriginId",
    onDelete: OnDeleteAction.SET_NULL,
  },
});
