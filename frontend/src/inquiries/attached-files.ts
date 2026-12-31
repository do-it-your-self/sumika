// API でも、同じ大きさと数で断る（backend/app/inquiries/attachments.py）
export const MAX_FILES = 5;
const MAX_FILE_BYTES = 15 * 1024 * 1024;
export const ACCEPTED_TYPES = [
  "application/pdf",
  "image/jpeg",
  "image/png",
  "image/webp",
];

/** 同じファイルを 2 回選んでも、1 つにまとめるための印。 */
export function keyOf(file: File) {
  return `${file.name}-${file.size}-${file.lastModified}`;
}

/** 選んだファイルを足す。足せないものがあれば、理由を返して、足せる分だけを足す。 */
export function addFiles(current: File[], chosen: File[]) {
  const files = [...current];
  let refusal: string | undefined;
  for (const file of chosen) {
    if (files.some((other) => keyOf(other) === keyOf(file))) continue;
    if (!ACCEPTED_TYPES.includes(file.type)) {
      refusal = "添えられるのは、PDF と画像（JPEG、PNG、WebP）だけです";
      continue;
    }
    if (file.size > MAX_FILE_BYTES) {
      refusal = "ファイルは、1 つ 15 MB までにしてください";
      continue;
    }
    if (files.length >= MAX_FILES) {
      refusal = `ファイルは、1 回に ${MAX_FILES} つまでにしてください`;
      continue;
    }
    files.push(file);
  }
  return { files, refusal };
}
