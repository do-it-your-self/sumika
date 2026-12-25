import { useQuery } from "@tanstack/react-query";
import { X } from "lucide-react";
import { useEffect, useRef } from "react";
import type { DocumentPage } from "../api";
import { getPropertyDocumentPageImageOptions } from "../api/@tanstack/react-query.gen";
import { BlobImage } from "../photos/BlobImage";
import { retryUnlessAnswered } from "../query-client";

interface SourcePageProps {
  page: DocumentPage;
  onClose: () => void;
}

/** 答えの根拠にした、資料の画像か PDF のページ。チャットの横に、家の表示に重ねて出す。 */
export function SourcePage({ page, onClose }: SourcePageProps) {
  const image = useQuery({
    ...getPropertyDocumentPageImageOptions({ path: { page_id: page.page_id } }),
    retry: retryUnlessAnswered,
  });
  const closeRef = useRef<HTMLButtonElement>(null);
  // 閉じたら、押した札に戻す
  useEffect(() => {
    const opener = document.activeElement;
    closeRef.current?.focus();
    return () => {
      if (opener instanceof HTMLElement) opener.focus();
    };
  }, []);
  const name = describePage(page);

  return (
    <section
      id="source-page"
      aria-label={name}
      onKeyDown={(event) => {
        if (event.key === "Escape") onClose();
      }}
      className="pointer-events-auto fixed inset-0 z-10 flex flex-col bg-background text-sm landscape:right-[26rem] short:right-0"
    >
      <div className="flex items-center justify-between gap-4 p-3 pl-4">
        <h2 className="truncate font-bold">{name}</h2>
        <button
          ref={closeRef}
          type="button"
          aria-label="閉じる"
          onClick={onClose}
          className="grid size-11 shrink-0 place-content-center rounded-lg bg-field"
        >
          <X aria-hidden="true" className="size-5" />
        </button>
      </div>
      {/* 縦に長いページは、中で送って読む */}
      <div
        key={page.page_id}
        className="min-h-0 flex-1 overflow-y-auto overscroll-contain px-4 pb-4"
      >
        {image.isPending && <p>読み込んでいます</p>}
        {image.isError && (
          <p role="alert" className="text-red-300">
            {explainFailure(image.error.detail)}
          </p>
        )}
        {image.data && (
          <BlobImage image={image.data} label={name} className="mx-auto" />
        )}
      </div>
    </section>
  );
}

function describePage({ file_name, page_number }: DocumentPage) {
  if (page_number === null) return file_name;
  return `${file_name} ${page_number} ページ目`;
}

/** reason は、API が返した理由。つながらなかったときや、サーバーの誤りのときは、文ではない。 */
function explainFailure(reason: unknown) {
  if (typeof reason === "string") return reason;
  return "読み込めませんでした。時間をおいて、もう一度開いてください";
}
