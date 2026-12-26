import { Folder } from "lucide-react";
import { Link, useNavigate } from "react-router";
import type { DocumentDetail } from "../api";
import { FolderDropZone } from "../property-documents/FolderDropZone";
import type { ChosenFolder } from "../property-documents/read-folder";
import { usePropertyDocuments } from "../property-documents/use-property-documents";

/** 不動産会社が、物件の資料を見て、新しくアップロードするための画面。 */
export function PropertyDocumentsPage() {
  const navigate = useNavigate();
  const { documents, failure } = usePropertyDocuments();

  /** フォルダの名前とファイルを入れた、入力の画面を開く。 */
  function upload(folder: ChosenFolder) {
    navigate("new", { state: { folder } });
  }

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
      <div className="grid items-start gap-6 md:grid-cols-2">
        <DocumentFolders documents={documents} />
        <FolderDropZone onChoose={upload} />
      </div>
    </div>
  );
}

/** 資料 1 件を 1 つのフォルダとして並べる。押すと、その資料を開く。 */
function DocumentFolders({ documents }: { documents?: DocumentDetail[] }) {
  if (documents?.length === 0) return <p>資料はまだありません</p>;
  return (
    <ul className="grid grid-cols-2 gap-2 sm:grid-cols-3">
      {documents?.map((document) => (
        <li key={document.id}>
          <Link
            to={String(document.id)}
            className="grid h-full content-start justify-items-center gap-1 rounded-2xl p-3 text-center text-sm hover:bg-panel"
          >
            <Folder
              aria-hidden="true"
              strokeWidth={1}
              className="size-16 fill-accent/20 text-accent"
            />
            <span className="wrap-anywhere">{document.title}</span>
          </Link>
        </li>
      ))}
    </ul>
  );
}
