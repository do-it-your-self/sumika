import { describeSize, FILE_KINDS } from "./file-kinds";

interface FileRowProps {
  name: string;
  /** 例：application/pdf */
  type: string;
  bytes: number;
  onRemove: () => void;
}

/** 資料に添えるファイル 1 つ。 */
export function FileRow({ name, type, bytes, onRemove }: FileRowProps) {
  return (
    <li className="flex flex-wrap items-center gap-x-3 rounded-lg bg-field px-4 py-1">
      <span className="w-10 shrink-0 text-sm text-foreground/70">
        {FILE_KINDS[type]}
      </span>
      <span className="wrap-anywhere min-w-32 flex-1 py-2">{name}</span>
      {/* 狭い画面で次の行に回るときも、大きさと「外す」を離さない */}
      <span className="ml-auto flex shrink-0 items-center gap-3">
        <span className="text-sm text-foreground/70">
          {describeSize(bytes)}
        </span>
        <button
          type="button"
          aria-label={`${name} を外す`}
          onClick={onRemove}
          className="leading-10 underline"
        >
          外す
        </button>
      </span>
    </li>
  );
}
