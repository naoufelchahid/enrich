import {
  definePageLayout,
  PageLayoutTabLayoutMode,
  PageLayoutType,
} from "twenty-sdk/define";
import { LIST_COMPONENT } from "../components/CampaignList";

export const CAMPAIGN_PAGE = "e7b63051-be48-480b-82e2-804df0f9035f";

export default definePageLayout({
  universalIdentifier: CAMPAIGN_PAGE,
  name: "Recherche par secteur",
  type: PageLayoutType.STANDALONE_PAGE,
  tabs: [
    {
      universalIdentifier: "cbbeaa50-30c7-4c41-8ec9-f866f4b40e18",
      title: "Recherche par secteur",
      position: 0,
      layoutMode: PageLayoutTabLayoutMode.GRID,
      widgets: [
        {
          universalIdentifier: "be860965-3110-4257-8b27-b0347a9ab02e",
          title: "Recherche par secteur",
          type: "FRONT_COMPONENT",
          gridPosition: { row: 0, column: 0, rowSpan: 8, columnSpan: 12 },
          configuration: {
            configurationType: "FRONT_COMPONENT",
            frontComponentUniversalIdentifier: LIST_COMPONENT,
          },
        },
      ],
    },
  ],
});
