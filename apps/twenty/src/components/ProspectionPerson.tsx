import { defineFrontComponent } from "twenty-sdk/define";
import { useRecordId } from "twenty-sdk/front-component";
import { Pilotage } from "./Brouillons";
function Personne() {
  const id = useRecordId();
  return id ? <Pilotage key={id} id={id} /> : <Pilotage />;
}
export default defineFrontComponent({
  universalIdentifier: "0d245957-adc1-49ac-a8ed-65f5581d2f53",
  name: "Prospection de la personne",
  component: Personne,
});
