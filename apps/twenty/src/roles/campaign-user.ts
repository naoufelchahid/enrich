import { defineRole } from "twenty-sdk/define";
import { CAMPAIGN_OBJECT } from "../objects/campaign";

export default defineRole({
  universalIdentifier: "c739e7bb-4eda-4ee0-ae23-5ad2a4e7061a",
  label: "Recherche par secteur",
  canReadAllObjectRecords: false,
  canUpdateAllObjectRecords: false,
  canSoftDeleteAllObjectRecords: false,
  canDestroyAllObjectRecords: false,
  objectPermissions: [
    {
      objectUniversalIdentifier: CAMPAIGN_OBJECT,
      canReadObjectRecords: true,
      canUpdateObjectRecords: true,
      canSoftDeleteObjectRecords: false,
      canDestroyObjectRecords: false,
    },
  ],
});
