import { ChevronRight } from "lucide-react";
import { Link } from "react-router";
import { PropertyName } from "../property-documents/PropertyName";
import { usePropertyDocuments } from "../property-documents/use-property-documents";

/** 不動産会社が、物件の資料を見て、新しく書くための画面。 */
export function PropertyDocumentsPage() {
  const { propertyId, documents, failure } = usePropertyDocuments();

  if (failure) {
    return (
      <p role="alert" className="mx-auto max-w-5xl text-alert">
        {failure}
      </p>
    );
  }
  return (
    <div className="mx-auto grid max-w-5xl gap-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="grid gap-1">
          <h1 className="font-bold text-2xl">物件の資料</h1>
          <PropertyName propertyId={propertyId} />
        </div>
        <Link
          to="new"
          className="rounded-lg bg-accent px-5 py-3 font-bold text-background"
        >
          資料を書く
        </Link>
      </div>
      {documents?.length === 0 && <p>書いた資料はまだありません</p>}
      <ul className="grid gap-3">
        {documents?.map((document) => (
          <li key={document.id}>
            <Link
              to={String(document.id)}
              className="flex items-center justify-between gap-4 rounded-lg border border-line bg-panel px-5 py-4 hover:border-accent"
            >
              <span className="wrap-anywhere min-w-0">{document.title}</span>
              <ChevronRight className="size-5 shrink-0" aria-hidden />
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}
