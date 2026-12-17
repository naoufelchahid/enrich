import {
  defineField,
  FieldType,
  STANDARD_OBJECT,
  RelationType,
} from "twenty-sdk/define";
import { CAMPAIGN_OBJECT } from "./campaign";

export default defineField({
  universalIdentifier: "326f3d82-f006-56b1-8ebe-619d7f995925",
  objectUniversalIdentifier: CAMPAIGN_OBJECT,
  name: "originPeople",
  label: "Personnes créées",
  type: FieldType.RELATION,
  relationTargetObjectMetadataUniversalIdentifier:
    STANDARD_OBJECT.person.universalIdentifier,
  relationTargetFieldMetadataUniversalIdentifier:
    "21863e61-9e12-5620-a90c-70039f2a4f2d",
  universalSettings: { relationType: RelationType.ONE_TO_MANY },
});
