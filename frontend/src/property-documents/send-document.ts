import {
  attachPropertyDocumentFile,
  createPropertyDocument,
  type DocumentDetail,
  type DocumentText,
  deletePropertyDocumentFile,
  updatePropertyDocument,
} from "../api";
import { readReason } from "./explain-failure";

/** 送れなかったものを、画面にそのまま出せる文で知らせる。 */
export class SendFailure extends Error {
  constructor(what: string, cause: unknown) {
    const reason =
      readReason(cause) ??
      "通信の状態を確かめて、もう一度「保存する」を押してください";
    super(`${what}を保存できませんでした。${reason}`, { cause });
  }
}

/** 資料の題名と本文を送る。まだ無い資料なら、新しく作る。 */
export async function sendText(
  propertyId: number,
  documentId: number | undefined,
  body: DocumentText,
): Promise<DocumentDetail> {
  try {
    if (documentId === undefined) {
      const created = await createPropertyDocument({
        path: { property_id: propertyId },
        body,
        throwOnError: true,
      });
      return created.data;
    }
    const updated = await updatePropertyDocument({
      path: { document_id: documentId },
      body,
      throwOnError: true,
    });
    return updated.data;
  } catch (error) {
    throw new SendFailure("資料", error);
  }
}

/** 資料にファイルを添える。 */
export async function sendFile(documentId: number, file: File) {
  try {
    const attached = await attachPropertyDocumentFile({
      path: { document_id: documentId },
      body: { file },
      throwOnError: true,
    });
    return attached.data;
  } catch (error) {
    throw new SendFailure(`「${file.name}」`, error);
  }
}

/** 資料からファイルを外す。もう外れていれば、何もしない。 */
export async function removeFile(fileId: number) {
  const { error, response } = await deletePropertyDocumentFile({
    path: { file_id: fileId },
  });
  if (error && response?.status !== 404) {
    throw new SendFailure("ファイルを外したこと", error);
  }
}
