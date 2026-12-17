import {
  defineField,
  FieldType,
  STANDARD_OBJECT,
  RelationType,
} from "twenty-sdk/define";
import { CAMPAIGN_OBJECT } from "./campaign";

export default defineField({
  universalIdentifier: "fa4b2b28-01a7-58ae-965a-ab35b3fc0199",
  objectUniversalIdentifier: CAMPAIGN_OBJECT,
  name: "originCompanies",
  label: "Entreprises créées",
  type: FieldType.RELATION,
  relationTargetObjectMetadataUniversalIdentifier:
    STANDARD_OBJECT.company.universalIdentifier,
  relationTargetFieldMetadataUniversalIdentifier:
    "f1975504-eb7a-5151-af84-019a70ee0682",
  universalSettings: { relationType: RelationType.ONE_TO_MANY },
});
