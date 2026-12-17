import { defineFrontComponent } from "twenty-sdk/define";
import { Pilotage } from "./Brouillons";
function Global() {
  return <Pilotage />;
}
export default defineFrontComponent({
  universalIdentifier: "2a1811d2-682e-45a0-86cc-71f034644678",
  name: "Piloter la prospection",
  component: Global,
});
