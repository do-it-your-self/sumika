import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import type { PropertyDetail } from "../api";
import { getPropertyImageThumbnailOptions } from "../api/@tanstack/react-query.gen";
import { BlobImage } from "../photos/BlobImage";
import { useSeen } from "../photos/use-seen";
import { retryUnlessExplained } from "../property-documents/explain-failure";
import { NoImage } from "./NoImage";

/** 物件の 1 枚目の画像。親の枠いっぱいに広げ、はみ出る所は切る。 */
export function PropertyThumbnail({ property }: { property: PropertyDetail }) {
  const [first] = property.image_ids;
  if (first === undefined) return <NoImage />;
  // 1 枚目を消すと、番号が変わる。前の画像を読み込めなかったことを、引き継がない
  return <ThumbnailImage key={first} id={first} />;
}

/** 画面に入ってから読み込む。 */
function ThumbnailImage({ id }: { id: number }) {
  const { ref, seen } = useSeen<HTMLDivElement>();
  const [broken, setBroken] = useState(false);
  const { data: image, isError } = useQuery({
    ...getPropertyImageThumbnailOptions({ path: { image_id: id } }),
    enabled: seen,
    // 同じ番号の画像は、あとから変わらない
    staleTime: Number.POSITIVE_INFINITY,
    retry: retryUnlessExplained,
  });

  if (isError || broken) return <NoImage />;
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
