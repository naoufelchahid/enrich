import {
  defineNavigationMenuItem,
  NavigationMenuItemType,
} from "twenty-sdk/define";
import { PROSPECTION_PAGE } from "../pages/prospection";

export default defineNavigationMenuItem({
  universalIdentifier: "fd1d5901-f912-42f2-bf75-828d3cb6bf8c",
  type: NavigationMenuItemType.PAGE_LAYOUT,
  name: "Prospection",
  icon: "IconMail",
  position: 1,
  pageLayoutUniversalIdentifier: PROSPECTION_PAGE,
});
