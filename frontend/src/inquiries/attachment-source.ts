import { type UseQueryResult, useQuery } from "@tanstack/react-query";
import { createContext, useContext } from "react";
import {
  getInquiryFileOptions,
  getMemoImageOptions,
  getMemoPictureOptions,
  getMemoThumbnailOptions,
  getOwnInquiryFileOptions,
  getQuotedMemoImageOptions,
  getQuotedMemoPictureOptions,
  getQuotedMemoThumbnailOptions,
} from "../api/@tanstack/react-query.gen";

type BlobResult = UseQueryResult<Blob, unknown>;

/**
 * 添えたファイルと、引用したメモの画像の読み込み方。
 * 内見している人は自分の問い合わせとメモとして、会社は届いた問い合わせとして読む。
 */
export interface AttachmentSource {
  useFile: (fileId: number) => BlobResult;
  useMemoThumbnail: (memoId: number) => BlobResult;
  /** AI で変えた画像。無いメモでは読まない */
  useMemoPicture: (memoId: number, exists: boolean) => BlobResult;
  useMemoImage: (memoId: number, imageId: string) => BlobResult;
}

/** 内見している人。メモは自分のもの。 */
export function viewerSource(propertyId: number): AttachmentSource {
  return {
    useFile: (fileId) =>
      useQuery(
        getOwnInquiryFileOptions({
          path: { property_id: propertyId, file_id: fileId },
        }),
      ),
    useMemoThumbnail: (memoId) =>
      useQuery(getMemoThumbnailOptions({ path: { memo_id: memoId } })),
    useMemoPicture: (memoId, exists) =>
      useQuery({
        ...getMemoPictureOptions({
          path: { memo_id: memoId, version: "edited" },
        }),
        enabled: exists,
      }),
    useMemoImage: (memoId, imageId) =>
      useQuery(
        getMemoImageOptions({ path: { memo_id: memoId, image_id: imageId } }),
      ),
  };
}

/** 物件を持つ会社。メモは、問い合わせに引用されたもの。 */
export const companySource: AttachmentSource = {
  useFile: (fileId) =>
    useQuery(getInquiryFileOptions({ path: { file_id: fileId } })),
  useMemoThumbnail: (memoId) =>
    useQuery(getQuotedMemoThumbnailOptions({ path: { memo_id: memoId } })),
  useMemoPicture: (memoId, exists) =>
    useQuery({
      ...getQuotedMemoPictureOptions({
        path: { memo_id: memoId, version: "edited" },
      }),
      enabled: exists,
    }),
  useMemoImage: (memoId, imageId) =>
    useQuery(
      getQuotedMemoImageOptions({
        path: { memo_id: memoId, image_id: imageId },
      }),
    ),
};

export const AttachmentSourceContext = createContext<AttachmentSource | null>(
  null,
);

export function useAttachmentSource(): AttachmentSource {
  const source = useContext(AttachmentSourceContext);
  if (!source) throw new Error("AttachmentSourceContext の中で使ってください");
  return source;
}
