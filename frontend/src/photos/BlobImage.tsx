import { useEffect, useState } from "react";

interface BlobImageProps {
  /** 受け取るまでは undefined */
  image?: Blob;
  /** 読み上げる言葉。飾りとして出すなら、渡さない */
  label?: string;
  className?: string;
  /** 画像として開けなかったとき */
  onError?: () => void;
}

/**
 * API から受け取った画像。
 * API の URL を src に直に書くと、ログインの情報が付かず、断られる。
 */
export function BlobImage({
  image,
  label = "",
  className,
  onError,
}: BlobImageProps) {
  const [url, setUrl] = useState<string>();

  useEffect(() => {
    if (!image) return;
    const url = URL.createObjectURL(image);
    setUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [image]);

  return <img src={url} alt={label} className={className} onError={onError} />;
}
