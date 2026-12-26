import { ChevronRight } from "lucide-react";
import { Link } from "react-router";
import { usePropertyDocuments } from "../property-documents/use-property-documents";

/** 不動産会社が、物件の資料を見て、新しく書くための画面。 */
export function PropertyDocumentsPage() {
  const { documents, failure } = usePropertyDocuments();

  if (failure) {
    return (
      <p role="alert" className="mx-auto max-w-5xl text-alert">
        {failure}
      </p>
    );
  }
  return (
    <div className="mx-auto grid max-w-5xl gap-6">
      <h3 className="sr-only">物件の資料</h3>
      <Link
        to="new"
        className="justify-self-end rounded-lg bg-accent px-5 py-3 font-bold text-background"
      >
        資料を書く
      </Link>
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
