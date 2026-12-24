import { useEffect, useState } from "react";

export interface PlanImage {
  url: string;
  /** 幅を 1 としたときの高さ */
  height: number;
}

/** API から受け取った間取り図の画像を、SVG に置けるようにする。 */
export function usePlanImage(file?: Blob): PlanImage | undefined {
  const [image, setImage] = useState<PlanImage>();

  useEffect(() => {
    if (!file) return;
    const url = URL.createObjectURL(file);
    const picture = new Image();
    picture.onload = () =>
      setImage({ url, height: picture.naturalHeight / picture.naturalWidth });
    picture.src = url;
    return () => {
      picture.onload = null;
      setImage(undefined);
      URL.revokeObjectURL(url);
    };
  }, [file]);

  return image;
}
