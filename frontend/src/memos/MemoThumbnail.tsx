import { useQuery } from "@tanstack/react-query";
import { getMemoThumbnailOptions } from "../api/@tanstack/react-query.gen";
import { BlobImage } from "../photos/BlobImage";

/** 残したメモのサムネイル。囲んだ所の画像。 */
export function MemoThumbnail({
  memoId,
  className,
}: {
  memoId: number;
  className: string;
}) {
  const { data } = useQuery(
    getMemoThumbnailOptions({ path: { memo_id: memoId } }),
  );
  return <BlobImage image={data} label="囲んだ所" className={className} />;
}
