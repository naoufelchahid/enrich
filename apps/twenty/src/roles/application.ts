import { defineApplicationRole } from "twenty-sdk/define";

import { CAMPAIGN_OBJECT } from "../objects/campaign";

export default defineApplicationRole({
  universalIdentifier: "e5c0c3cb-dd38-40f3-863c-11540fd36e8a",
  label: "Application Recherche par secteur",
  objectPermissions: [
    {
      objectUniversalIdentifier: CAMPAIGN_OBJECT,
      canReadObjectRecords: true,
      canUpdateObjectRecords: true,
    },
  ],
  canReadAllObjectRecords: false,
  canUpdateAllObjectRecords: false,
  canSoftDeleteAllObjectRecords: false,
  canDestroyAllObjectRecords: false,
});
