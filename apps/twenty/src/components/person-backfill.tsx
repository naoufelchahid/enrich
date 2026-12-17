import { defineFrontComponent } from "twenty-sdk/define";
import { useRecordId } from "twenty-sdk/front-component";
import { BackfillForm } from "./TrackingForms";

function RecordAction() {
  const id = useRecordId();
  return id ? (
    <BackfillForm key={id} id={id} kind="people" />
  ) : (
    <p>Ouvrez une seule fiche.</p>
  );
}
export default defineFrontComponent({
  universalIdentifier: "7c49a3d1-f08f-5163-a4cc-7cc4de393ac5",
  name: "Prévisualiser le rattrapage (people)",
  component: RecordAction,
});
