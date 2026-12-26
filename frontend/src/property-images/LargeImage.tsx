import { useQuery } from "@tanstack/react-query";
import { getPropertyImageOptions } from "../api/@tanstack/react-query.gen";
import { BlobImage } from "../photos/BlobImage";
import { retryUnlessExplained } from "../property-documents/explain-failure";
import { NoImage } from "./NoImage";

interface LargeImageProps {
  id: number;
  /** 読み上げる言葉。飾りとして出すなら、渡さない */
  label?: string;
  className: string;
}

/** 物件の画像を、大きく出す。 */
export function LargeImage({ id, label, className }: LargeImageProps) {
  const { data: image, isError } = useQuery({
    ...getPropertyImageOptions({ path: { image_id: id } }),
    // 同じ番号の画像は、あとから変わらない
    staleTime: Number.POSITIVE_INFINITY,
    retry: retryUnlessExplained,
  });

  if (isError) return <NoImage />;
  if (!image) return null;
  return <BlobImage image={image} label={label} className={className} />;
}
