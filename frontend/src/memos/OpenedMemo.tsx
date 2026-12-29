import { useQuery } from "@tanstack/react-query";
import { createPortal } from "react-dom";
import { getMemoImage, type MemoDetail } from "../api";
import { MemoWriter, type MemoWriterProps } from "./MemoWriter";
import type { PastedImage } from "./note-paper";

/** 残したメモを開いて、書き足す。貼ってある画像の中身を受け取ってから、ノートを出す。 */
export function OpenedMemo({
  memo,
  ...props
}: MemoWriterProps & { memo: MemoDetail }) {
  const pictures = useQuery({
    queryKey: ["memo-pictures", memo.id],
    queryFn: () => readImages(memo),
    // 開くたびに読み直し、開いている間は読み直さない
    gcTime: 0,
    staleTime: Number.POSITIVE_INFINITY,
  });

  if (pictures.data) {
    return <MemoWriter {...props} opened={{ memo, images: pictures.data }} />;
  }
  if (!props.panel.place) return null;
  let message = "メモを開いています";
  if (pictures.isError) message = "メモを開けませんでした";
  return createPortal(
    <p
      role="status"
      data-tool-panel
      className="pointer-events-auto rounded-2xl bg-panel p-4 text-sm shadow-md"
    >
      {message}
    </p>,
    props.panel.place,
  );
}

async function readImages(memo: MemoDetail): Promise<PastedImage[]> {
  return Promise.all(
    memo.images.map(async (place) => {
      const { data } = await getMemoImage({
        path: { memo_id: memo.id, image_id: place.id },
        throwOnError: true,
      });
      return { ...place, data: await toBase64(data) };
    }),
  );
}

function toBase64(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result).split(",")[1]);
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(blob);
  });
}
