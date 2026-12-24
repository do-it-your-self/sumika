import { useParams } from "react-router";
import { DeleteDocumentButton } from "../property-documents/DeleteDocumentButton";
import { DocumentForm } from "../property-documents/DocumentForm";
import { usePropertyDocuments } from "../property-documents/use-property-documents";

/** 不動産会社が、物件の資料を直したり、消したりする画面。 */
export function EditDocumentPage() {
  const documentId = Number(useParams().documentId);
  const { propertyId, documents, failure } = usePropertyDocuments();
  const document = documents?.find(({ id }) => id === documentId);

  if (failure || (documents && !document)) {
    return (
      <p role="alert" className="mx-auto max-w-5xl text-red-300">
        {failure ?? "資料が見つかりません"}
      </p>
    );
  }
  if (!document) return null;
  return (
    <>
      <DocumentForm
        title="物件の資料を直す"
        propertyId={propertyId}
        document={document}
      />
      <DeleteDocumentButton propertyId={propertyId} document={document} />
    </>
  );
}
