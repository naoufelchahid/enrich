import {
  definePageLayout,
  PageLayoutTabLayoutMode,
  PageLayoutType,
} from "twenty-sdk/define";

export const PROSPECTION_PAGE = "840ba70c-bf6b-4783-95b2-1512c4d9bcb4";

export default definePageLayout({
  universalIdentifier: PROSPECTION_PAGE,
  name: "Prospection",
  type: PageLayoutType.STANDALONE_PAGE,
  tabs: [
    {
      universalIdentifier: "cde2f408-11c0-450a-a386-eace899c3374",
      title: "Brouillons",
      position: 0,
      layoutMode: PageLayoutTabLayoutMode.VERTICAL_LIST,
      widgets: [
        {
          universalIdentifier: "d3f947cc-d544-47f1-b4e5-445fe6742ef8",
          title: "\u00a0", // Twenty requires a nonempty widget title.
          type: "FRONT_COMPONENT",
          configuration: {
            configurationType: "FRONT_COMPONENT",
            frontComponentUniversalIdentifier:
              "2a1811d2-682e-45a0-86cc-71f034644678",
          },
        },
      ],
    },
  ],
});
