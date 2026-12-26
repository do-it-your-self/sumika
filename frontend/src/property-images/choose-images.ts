import { MB } from "../property-documents/file-kinds";

export const IMAGE_TYPES = ["image/jpeg", "image/png", "image/webp"];
// API でも、同じ大きさと数で断る（backend/app/property_images/attachments.py）
const MAX_IMAGE_BYTES = 20 * MB;
export const MAX_IMAGES = 20;

/** 選んだファイルを、物件に足せる画像と、足せないものの理由に分ける。count は、もうある画像の数。 */
export function chooseImages(files: File[], count: number) {
  const fine = files.filter((file) => !explainRefusal(file));
  const refusals = files
    .map(explainRefusal)
    .filter((reason) => reason !== undefined);
  const room = MAX_IMAGES - count;
  if (fine.length > room) {
    refusals.push(
      `画像は ${MAX_IMAGES} 枚までなので、${fine.length - room} 枚は追加しませんでした`,
    );
  }
  return { chosen: fine.slice(0, room), refusals };
}

function explainRefusal(file: File): string | undefined {
  if (!IMAGE_TYPES.includes(file.type)) {
    return `「${file.name}」は追加できません。画像（JPEG、PNG、WebP）にしてください`;
  }
  if (file.size > MAX_IMAGE_BYTES) {
    return `「${file.name}」は大きすぎます。1 枚 20 MB までにしてください`;
  }
  return undefined;
}
