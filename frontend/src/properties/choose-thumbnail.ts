import { MB } from "../property-documents/file-kinds";

export const THUMBNAIL_TYPES = ["image/jpeg", "image/png", "image/webp"];
// API でも、同じ大きさで断る（backend/app/property_thumbnails/saving.py）
const MAX_IMAGE_BYTES = 20 * MB;

/** サムネイルにできない画像なら、その理由。 */
export function explainWrongImage(file: File): string | undefined {
  if (!THUMBNAIL_TYPES.includes(file.type)) {
    return "選べるのは、画像（JPEG、PNG、WebP）だけです";
  }
  if (file.size > MAX_IMAGE_BYTES) {
    return "画像が大きすぎます。20 MB までにしてください";
  }
  return undefined;
}
