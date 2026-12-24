import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router";
import type { DocumentDetail } from "../api";
import {
  deletePropertyDocumentMutation,
  listPropertyDocumentsQueryKey,
} from "../api/@tanstack/react-query.gen";
import { readReason } from "./explain-failure";

interface DeleteDocumentButtonProps {
  propertyId: number;
  document: DocumentDetail;
}

/** 資料を、添えたファイルごと消すボタン。 */
export function DeleteDocumentButton({
  propertyId,
  document,
}: DeleteDocumentButtonProps) {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const deletion = useMutation({
    ...deletePropertyDocumentMutation(),
    onSuccess: () => {
      navigate(`/company/properties/${propertyId}/documents`);
      // 消した資料が、一覧に一瞬でも見えないように、覚えている一覧を捨てる
      queryClient.removeQueries({
        queryKey: listPropertyDocumentsQueryKey({
          path: { property_id: propertyId },
        }),
      });
    },
  });

  function confirmAndDelete() {
    // 資料を保存している間は消さない
    if (queryClient.isMutating()) return;
    const question = `「${document.title}」を、添えたファイルごと消します。元に戻せません。`;
    if (!window.confirm(question)) return;
    deletion.mutate({ path: { document_id: document.id } });
  }

  let failure: string | undefined;
  if (deletion.isError) {
    failure =
      readReason(deletion.error) ??
      "資料を消せませんでした。通信の状態を確かめて、もう一度試してください";
  }

  return (
    <div className="mx-auto mt-10 max-w-5xl">
      <button
        type="button"
        disabled={deletion.isPending}
        onClick={confirmAndDelete}
        className="text-red-300 leading-10 underline disabled:opacity-60"
      >
        この資料を消す
      </button>
      <p role="alert" className="min-h-5 text-red-300 text-sm">
        {failure}
      </p>
    </div>
  );
}
