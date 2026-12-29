import { useQuery } from "@tanstack/react-query";
import { getMemoImageOptions } from "../api/@tanstack/react-query.gen";
import { BlobImage } from "../photos/BlobImage";

interface MemoImageProps {
  memoId: number;
  imageId: string;
  className: string;
}

/** 残したメモに貼ってある画像。 */
export function MemoImage({ memoId, imageId, className }: MemoImageProps) {
  const { data } = useQuery(
    getMemoImageOptions({ path: { memo_id: memoId, image_id: imageId } }),
  );
  return <BlobImage image={data} label="貼った画像" className={className} />;
}
