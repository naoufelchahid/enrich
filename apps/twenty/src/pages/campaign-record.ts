import { RECORD_COMPONENT } from "../components/CampaignRecord";
import { CAMPAIGN_OBJECT } from "../objects/campaign";
import {
  definePageLayout,
  PageLayoutTabLayoutMode,
  PageLayoutType,
} from "twenty-sdk/define";

export const CAMPAIGN_PAGE = "a90969f4-1848-44b2-8610-09e0e26e0eb1";

export default definePageLayout({
  universalIdentifier: CAMPAIGN_PAGE,
  name: "Fiche campagne",
  type: PageLayoutType.RECORD_PAGE,
  objectUniversalIdentifier: CAMPAIGN_OBJECT,
  tabs: [
    {
      universalIdentifier: "b499bb78-0717-40d8-8515-53d2c248b522",
      title: "Fiche campagne",
      position: 0,
      layoutMode: PageLayoutTabLayoutMode.GRID,
      widgets: [
        {
          universalIdentifier: "a14b1ef0-4ce7-4bef-a6bf-dac6a87e9974",
          title: "Suivi de la campagne",
          type: "FIELD",
          objectUniversalIdentifier: CAMPAIGN_OBJECT,
          gridPosition: { row: 0, column: 0, rowSpan: 3, columnSpan: 12 },
          configuration: {
            configurationType: "FIELD",
            fieldMetadataId: "aa09effe-158e-4d03-a65f-000fd5b6a420",
            fieldDisplayMode: "FIELD",
          },
        },
        {
          universalIdentifier: "ef765fd6-f48b-46e8-91ca-daf557752323",
          title: "Critères de recherche",
          type: "FIELD",
          objectUniversalIdentifier: CAMPAIGN_OBJECT,
          gridPosition: { row: 3, column: 0, rowSpan: 3, columnSpan: 12 },
          configuration: {
            configurationType: "FIELD",
            fieldMetadataId: "266e7691-16d2-44a8-aa70-77aab17f725c",
            fieldDisplayMode: "FIELD",
          },
        },
        {
          universalIdentifier: "3159b7b4-5958-4459-a010-c3bebaecfbb8",
          title: "Exécution",
          type: "FIELD",
          objectUniversalIdentifier: CAMPAIGN_OBJECT,
          gridPosition: { row: 6, column: 0, rowSpan: 3, columnSpan: 12 },
          configuration: {
            configurationType: "FIELD",
            fieldMetadataId: "fea412ef-91a9-4c08-be60-065a6a26c497",
            fieldDisplayMode: "FIELD",
          },
        },
        {
          universalIdentifier: "ded59f6e-b386-418c-8a10-1d3c7b8775c1",
          title: "Compteurs",
          type: "FIELD",
          objectUniversalIdentifier: CAMPAIGN_OBJECT,
          gridPosition: { row: 9, column: 0, rowSpan: 3, columnSpan: 12 },
          configuration: {
            configurationType: "FIELD",
            fieldMetadataId: "0bdc36b1-a666-41cb-806e-c71fa725895c",
            fieldDisplayMode: "FIELD",
          },
        },
        {
          universalIdentifier: "c6b4a347-9135-4ace-ac97-a94b7d3693c1",
          title: "Motif",
          type: "FIELD",
          objectUniversalIdentifier: CAMPAIGN_OBJECT,
          gridPosition: { row: 12, column: 0, rowSpan: 3, columnSpan: 12 },
          configuration: {
            configurationType: "FIELD",
            fieldMetadataId: "f05b5b20-eaf3-448a-86a3-e6c69c6b9f08",
            fieldDisplayMode: "FIELD",
          },
        },
      ],
    },
    {
      universalIdentifier: "1ab4239f-d35d-44dc-98d8-01323e58573b",
      title: "Bilan",
      position: 1,
      layoutMode: PageLayoutTabLayoutMode.GRID,
      widgets: [
        {
          universalIdentifier: "37bc92de-32e7-4679-bdcf-a02e15d29bd6",
          title: "Résultats de la campagne",
          type: "FRONT_COMPONENT",
          gridPosition: { row: 0, column: 0, rowSpan: 16, columnSpan: 12 },
          configuration: {
            configurationType: "FRONT_COMPONENT",
            frontComponentUniversalIdentifier: RECORD_COMPONENT,
          },
        },
      ],
    },
  ],
});
