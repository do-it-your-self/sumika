import { useEffect, useState } from "react";

interface BlobImageProps {
  /** 受け取るまでは undefined */
  image?: Blob;
  className?: string;
}

/**
 * API から受け取った画像。飾りとして出すので、読み上げない。
 * API の URL を src に直に書くと、ログインの情報が付かず、断られる。
 */
export function BlobImage({ image, className }: BlobImageProps) {
  const [url, setUrl] = useState<string>();

  useEffect(() => {
    if (!image) return;
    const url = URL.createObjectURL(image);
    setUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [image]);

  return <img src={url} alt="" className={className} />;
}
