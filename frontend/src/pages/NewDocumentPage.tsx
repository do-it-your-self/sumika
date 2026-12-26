import { useLocation, useParams } from "react-router";
import { DocumentForm } from "../property-documents/DocumentForm";

/** 不動産会社が、物件の資料を新しくアップロードする画面。 */
export function NewDocumentPage() {
  const propertyId = Number(useParams().propertyId);

  const { state } = useLocation();

  return (
    <DocumentForm
      title="物件の資料をアップロードする"
      propertyId={propertyId}
      folder={state?.folder}
    />
  );
}
