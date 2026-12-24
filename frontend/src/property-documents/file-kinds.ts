/** 資料に添えられるファイルの種類と、画面に出す名前。 */
export const FILE_KINDS: Record<string, string> = {
  "application/pdf": "PDF",
  "image/jpeg": "JPG",
  "image/png": "PNG",
  "image/webp": "WebP",
};

const KB = 1024;
export const MB = 1024 * KB;

/** ファイルの大きさ。例：24.8 MB、312 KB */
export function describeSize(bytes: number): string {
  if (bytes >= MB) return `${(bytes / MB).toFixed(1)} MB`;
  return `${Math.ceil(bytes / KB)} KB`;
}
