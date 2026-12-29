import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { getMemoPictureOptions } from "../api/@tanstack/react-query.gen";
import {
  type PictureVersion,
  PictureVersions,
} from "../image-editing/PictureVersions";
import { BlobImage } from "../photos/BlobImage";

const LABELS: Record<PictureVersion, string> = {
  edited: "AI が作ったイメージ",
  original: "元の画像",
};

/** メモに残した、AI が作った画像。元の画像に切り替えられる。 */
export function MemoPictures({ memoId }: { memoId: number }) {
  const [version, setVersion] = useState<PictureVersion>("edited");
  const picture = useQuery(
    getMemoPictureOptions({ path: { memo_id: memoId, version } }),
  );
  return (
    <div className="grid justify-items-center gap-2">
      <BlobImage
        image={picture.data}
        label={LABELS[version]}
        className="aspect-video w-full bg-black object-contain"
      />
      {picture.isError && (
        <p role="alert" className="text-alert text-sm">
          画像を読み込めませんでした
        </p>
      )}
      <PictureVersions shown={version} onChange={setVersion} />
    </div>
  );
}
