import { defineApplication } from "twenty-sdk/define";

export default defineApplication({
  universalIdentifier: "9011f40e-06d6-458c-97cf-6186342c4c91",
  displayName: "Recherche par secteur",
  applicationVariables: {
    ENRICH_WORKSPACE_ID: {
      universalIdentifier: "8d72b0f3-785e-4c15-8ade-dbcdf714363f",
      description: "UUID du workspace autorisé",
      isSecret: false,
    },
    ENRICH_ACCOUNT_ID: {
      universalIdentifier: "b547b406-c8b2-4f4c-8840-1ff3639ed527",
      description: "UUID userWorkspaceId autorisé",
      isSecret: false,
    },
    ENRICH_ADMISSION_URL: {
      universalIdentifier: "839ec174-1d55-4148-8a6e-3d9dacc25e34",
      description: "URL complète du service /v1/campaigns",
      isSecret: false,
    },
    ENRICH_TWENTY_INTERNAL_URL: {
      universalIdentifier: "bec81208-70d2-4643-bfd5-7a3d1b225568",
      description: "URL Core accessible depuis la fonction",
      isSecret: false,
    },
    ENRICH_SERVICE_SECRET: {
      universalIdentifier: "17f82221-0be9-4562-860b-d3d84009d278",
      description: "Secret de la connexion au service",
      isSecret: true,
    },
  },
  description: "Lancement et suivi des campagnes de recherche.",
});
