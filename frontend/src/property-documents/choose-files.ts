import { FILE_KINDS, MB } from "./file-kinds";

// API でも、同じ大きさで断る（backend/app/property_documents/attachments.py）
const MAX_FILE_BYTES = 100 * MB;

/** 同じファイルを 2 回選んだことが分かるようにする、ファイルの見分け方。 */
export function identify(file: File): string {
  return `${file.name}/${file.size}/${file.lastModified}`;
}

/** 選んだファイルを、これまでに選んだものに足す。添えられないものは、足さずに理由を返す。 */
export function chooseFiles(chosen: File[], files: File[]) {
  const known = new Set(chosen.map(identify));
  const added = files.filter(
    (file) => !explainRefusal(file) && !known.has(identify(file)),
  );
  return {
    chosen: [...chosen, ...added],
    refusals: files
      .map(explainRefusal)
      .filter((reason) => reason !== undefined),
  };
}

function explainRefusal(file: File): string | undefined {
  if (!(file.type in FILE_KINDS)) {
    return `「${file.name}」は添えられません。PDF か画像（JPEG、PNG、WebP）にしてください`;
  }
  if (file.size > MAX_FILE_BYTES) {
    return `「${file.name}」は大きすぎます。1 つ 100 MB までにしてください`;
  }
  return undefined;
}
