import { useEffect, useState } from "react";
import type { InquiryFileDetail } from "../api";
import { useAttachmentSource } from "./attachment-source";

/** 添えたファイルを、置いた枠いっぱいに出す。PDF はブラウザーの PDF の表示で、画像は縦横の比を保って出す。 */
export function FileView({ file }: { file: InquiryFileDetail }) {
  const content = useAttachmentSource().useFile(file.id);
  const url = useBlobUrl(content.data);

  if (content.isError) {
    return (
      <p role="alert" className="p-4 text-alert">
        ファイルを開けませんでした。時間をおいて、もう一度開いてください
      </p>
    );
  }
  if (!url) return <p className="p-4 text-foreground/70">読み込んでいます</p>;
  if (file.content_type === "application/pdf") {
    return (
      <iframe src={url} title={file.original_name} className="size-full" />
    );
  }
  return (
    <img
      src={url}
      alt={file.original_name}
      className="size-full object-contain"
    />
  );
}

/** 画面で開ける、Blob の URL。閉じたら捨てる。 */
function useBlobUrl(blob: Blob | undefined) {
  const [url, setUrl] = useState<string>();
  useEffect(() => {
    if (!blob) return;
    const next = URL.createObjectURL(blob);
    setUrl(next);
    return () => URL.revokeObjectURL(next);
  }, [blob]);
  return url;
}
