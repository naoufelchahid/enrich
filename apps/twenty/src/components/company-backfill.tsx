import { defineFrontComponent } from "twenty-sdk/define";
import { useRecordId } from "twenty-sdk/front-component";
import { BackfillForm } from "./TrackingForms";

function RecordAction() {
  const id = useRecordId();
  return id ? (
    <BackfillForm key={id} id={id} kind="companies" />
  ) : (
    <p>Ouvrez une seule fiche.</p>
  );
}
export default defineFrontComponent({
  universalIdentifier: "89d9698d-2954-55cc-92db-3599a9bfc5fe",
  name: "Prévisualiser le rattrapage (companies)",
  component: RecordAction,
});
