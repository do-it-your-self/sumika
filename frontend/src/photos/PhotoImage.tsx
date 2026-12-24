import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { getPhotoImageOptions } from "../api/@tanstack/react-query.gen";

interface PhotoImageProps {
  photoId: number;
  className?: string;
}

/**
 * 家の写真。飾りとして出すので、読み上げない。
 * API の URL を src に直に書くと、ログインの情報が付かず、断られる。
 */
export function PhotoImage({ photoId, className }: PhotoImageProps) {
  const { data: image } = useQuery(
    getPhotoImageOptions({ path: { photo_id: photoId } }),
  );
  const [url, setUrl] = useState<string>();

  useEffect(() => {
    if (!image) return;
    const url = URL.createObjectURL(image);
    setUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [image]);

  return <img src={url} alt="" className={className} />;
}
