import { useQuery } from "@tanstack/react-query";
import { type ReactNode, useState } from "react";
import { getPropertyThumbnailOptions } from "../api/@tanstack/react-query.gen";
import { BlobImage } from "../photos/BlobImage";
import { useSeen } from "../photos/use-seen";
import { retryUnlessExplained } from "../property-documents/explain-failure";

interface PropertyThumbnailProps {
  /** 無ければ null */
  id: number | null;
  /** サムネイルが無いか、読み込めないときに、代わりに出すもの */
  children: ReactNode;
}

/** 物件のサムネイル。親の枠いっぱいに広げ、はみ出る所は切る。 */
export function PropertyThumbnail({ id, children }: PropertyThumbnailProps) {
  if (id === null) return children;
  // 差し替えると id が変わる。前の画像を読み込めなかったことを、引き継がない
  return (
    <ThumbnailImage key={id} id={id}>
      {children}
    </ThumbnailImage>
  );
}

/** 画面に入ってから読み込む。 */
function ThumbnailImage({ id, children }: { id: number; children: ReactNode }) {
  const { ref, seen } = useSeen<HTMLDivElement>();
  const [broken, setBroken] = useState(false);
  const { data: image, isError } = useQuery({
    ...getPropertyThumbnailOptions({ path: { thumbnail_id: id } }),
    enabled: seen,
    // 同じ id の画像は、あとから変わらない
    staleTime: Number.POSITIVE_INFINITY,
    retry: retryUnlessExplained,
  });

  if (isError || broken) return children;
  return (
    <div ref={ref} className="absolute inset-0">
      {image && (
        <BlobImage
          image={image}
          onError={() => setBroken(true)}
          className="size-full object-cover"
        />
      )}
    </div>
  );
}
