import {
  defineNavigationMenuItem,
  NavigationMenuItemType,
} from "twenty-sdk/define";
import { CAMPAIGN_PAGE } from "../pages/campaign-layouts";

export default defineNavigationMenuItem({
  universalIdentifier: "2bebbcc6-ba36-4164-9050-fa3fe2ca84ae",
  type: NavigationMenuItemType.PAGE_LAYOUT,
  name: "Recherche par secteur",
  icon: "IconSearch",
  position: 0,
  pageLayoutUniversalIdentifier: CAMPAIGN_PAGE,
});
