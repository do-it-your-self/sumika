import { useNavigate } from "react-router";
import { DocumentFolders } from "../property-documents/DocumentFolders";
import { FolderDropZone } from "../property-documents/FolderDropZone";
import type { Chosen } from "../property-documents/read-folder";
import { useFolderUploads } from "../property-documents/use-folder-uploads";
import { usePropertyDocuments } from "../property-documents/use-property-documents";

/** 不動産会社が、物件の資料を見て、新しくアップロードするための画面。 */
export function PropertyDocumentsPage() {
  const navigate = useNavigate();
  const { propertyId, documents, failure } = usePropertyDocuments();
  const { uploads, upload, dismiss } = useFolderUploads(propertyId);

  function choose({ folders, files }: Chosen) {
    for (const folder of folders) upload(folder);
    // フォルダに入っていないファイルには名前が無いので、タイトルを入れる画面を開く
    if (files.length > 0) navigate("new", { state: { files } });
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
        {documents && (
          <DocumentFolders
            documents={documents}
            uploads={uploads}
            onDismiss={dismiss}
          />
        )}
        <FolderDropZone onChoose={choose} />
      </div>
    </div>
  );
}
