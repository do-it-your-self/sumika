import { useQuery } from "@tanstack/react-query";
import { FileText, Image } from "lucide-react";
import { type Ref, useState } from "react";
import type { DocumentFileDetail } from "../api";
import { getPropertyDocumentFileThumbnailOptions } from "../api/@tanstack/react-query.gen";
import { BlobImage } from "../photos/BlobImage";
import { useSeen } from "../photos/use-seen";
import { retryUnlessExplained } from "./explain-failure";

/** もう添えてあるファイルの、小さい絵。画面に入ってから読み込む。 */
export function AttachedFilePicture({ file }: { file: DocumentFileDetail }) {
  const { ref, seen } = useSeen<HTMLDivElement>();
  const { data: image } = useQuery({
    ...getPropertyDocumentFileThumbnailOptions({ path: { file_id: file.id } }),
    enabled: seen,
    // 添えたファイルの中身は、あとから変わらない
    staleTime: Number.POSITIVE_INFINITY,
    retry: retryUnlessExplained,
  });
  return <PictureFrame ref={ref} type={file.content_type} image={image} />;
}

/** 選んだだけで、まだ送っていないファイルの絵。PDF は、送るまで絵にできない。 */
export function ChosenFilePicture({ file }: { file: File }) {
  const { ref, seen } = useSeen<HTMLDivElement>();
  let image: File | undefined;
  if (seen && file.type.startsWith("image/")) image = file;
  return <PictureFrame ref={ref} type={file.type} image={image} />;
}

interface PictureFrameProps {
  ref: Ref<HTMLDivElement>;
  type: string;
  /** 絵が無ければ、種類の分かる印を出す */
  image?: Blob;
}

function PictureFrame({ ref, type, image }: PictureFrameProps) {
  const [broken, setBroken] = useState(false);
  let Icon = Image;
  if (type === "application/pdf") Icon = FileText;

  return (
    <div
      ref={ref}
      className="relative grid aspect-square place-content-center overflow-hidden rounded-lg border border-foreground/15 bg-field"
    >
      <Icon aria-hidden="true" className="size-10 text-foreground/50" />
      {image && !broken && (
        <BlobImage
          image={image}
          onError={() => setBroken(true)}
          // 書類は、題名のある上の方を見せる
          className="absolute inset-0 size-full bg-white object-cover object-top"
        />
      )}
    </div>
  );
}
