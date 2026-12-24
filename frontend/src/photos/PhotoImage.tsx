import { useQuery } from "@tanstack/react-query";
import { getPhotoImageOptions } from "../api/@tanstack/react-query.gen";
import { BlobImage } from "./BlobImage";

interface PhotoImageProps {
  photoId: number;
  className?: string;
}

/** 家の写真。 */
export function PhotoImage({ photoId, className }: PhotoImageProps) {
  const { data: image } = useQuery(
    getPhotoImageOptions({ path: { photo_id: photoId } }),
  );
  return <BlobImage image={image} className={className} />;
}
