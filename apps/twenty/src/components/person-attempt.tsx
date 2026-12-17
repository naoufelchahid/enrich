import { defineFrontComponent } from "twenty-sdk/define";
import { useRecordId } from "twenty-sdk/front-component";
import { AttemptForm } from "./TrackingForms";

function RecordAction() {
  const id = useRecordId();
  return id ? <AttemptForm key={id} id={id} /> : <p>Ouvrez une seule fiche.</p>;
}
export default defineFrontComponent({
  universalIdentifier: "209d3e78-fd40-5e60-99f7-2f6fba23e97d",
  name: "Consigner un essai d’envoi (people)",
  component: RecordAction,
});
