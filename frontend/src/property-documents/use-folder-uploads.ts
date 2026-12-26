import { skipToken, useQuery, useQueryClient } from "@tanstack/react-query";
import { listPropertyDocumentsQueryKey } from "../api/@tanstack/react-query.gen";
import { chooseFiles } from "./choose-files";
import { readReason } from "./explain-failure";
import type { ChosenFolder } from "./read-folder";
import { SendFailure, sendFile, sendText } from "./send-document";

/** アップロードしているか、済んだのに知らせることが残っているフォルダ。 */
export interface FolderUpload {
  id: number;
  name: string;
  /** 送っている資料。一覧には、送り終えるまで出さない */
  documentId?: number;
  isSending: boolean;
  /** 送れなかったものと、その理由 */
  problems: string[];
}

let lastId = 0;

/**
 * フォルダ 1 つを資料 1 件にして送る。
 * 送っている間に別の画面へ移って戻っても続きが見えるように、様子を QueryClient に置く。
 */
export function useFolderUploads(propertyId: number) {
  const queryClient = useQueryClient();
  const queryKey = ["folder-uploads", propertyId];
  const { data: uploads = [] } = useQuery<FolderUpload[]>({
    queryKey,
    queryFn: skipToken,
    staleTime: Number.POSITIVE_INFINITY,
    gcTime: Number.POSITIVE_INFINITY,
  });

  function set(change: (uploads: FolderUpload[]) => FolderUpload[]) {
    queryClient.setQueryData<FolderUpload[]>(queryKey, (now = []) =>
      change(now),
    );
  }

  function dismiss(id: number) {
    set((now) => now.filter((upload) => upload.id !== id));
  }

  async function upload({ name, files }: ChosenFolder) {
    lastId += 1;
    const id = lastId;
    const update = (change: Partial<FolderUpload>) =>
      set((now) =>
        now.map((row) => {
          if (row.id === id) return { ...row, ...change };
          return row;
        }),
      );
    const { chosen, refusals } = chooseFiles([], files);
    const problems = [...refusals];
    if (chosen.length === 0) {
      problems.unshift("PDF か画像が無いので、資料を作りませんでした");
      set((now) => [...now, { id, name, isSending: false, problems }]);
      return;
    }

    set((now) => [...now, { id, name, isSending: true, problems: [] }]);
    try {
      const document = await sendText(propertyId, undefined, {
        title: name,
        body_md: null,
      });
      update({ documentId: document.id });
      for (const file of chosen) {
        // 1 つ送れなくても、残りは送る
        await sendFile(document.id, file).catch((error) =>
          problems.push(
            `「${file.name}」を送れませんでした。${explain(error)}`,
          ),
        );
      }
    } catch (error) {
      problems.unshift(`資料を作れませんでした。${explain(error)}`);
    }
    // 先に一覧を読み直して、送っている間の表示と入れ替わるようにする
    await queryClient.invalidateQueries({
      queryKey: listPropertyDocumentsQueryKey({
        path: { property_id: propertyId },
      }),
      refetchType: "all",
    });
    if (problems.length > 0) update({ isSending: false, problems });
    else dismiss(id);
  }

  return { uploads, upload, dismiss };
}

function explain(error: unknown) {
  let reason: string | undefined;
  if (error instanceof SendFailure) reason = readReason(error.cause);
  return reason ?? "通信の状態を確かめてください";
}
