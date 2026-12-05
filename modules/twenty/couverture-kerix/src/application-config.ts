import { defineApplication } from 'twenty-sdk/define';

export default defineApplication({
  universalIdentifier: '60216d6d-161f-46f3-9517-444819eeb4d6',
  displayName: 'Couverture Kerix',
  description: 'Suivi de la couverture des entreprises d’une rubrique Kerix.',
  applicationVariables: {
    URL_SERVICE_KERIX: {
      universalIdentifier: '32d6b65c-5df2-4a35-9bcc-76608ed3d1ba',
      description: 'URL HTTPS de la commande authentifiée du service Kerix.',
    },
  },
});
