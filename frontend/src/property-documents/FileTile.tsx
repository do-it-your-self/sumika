import { Trash2 } from "lucide-react";
import type { ReactNode } from "react";
import { describeSize, FILE_KINDS } from "./file-kinds";

interface FileTileProps {
  name: string;
  /** 例：application/pdf */
  type: string;
  bytes: number;
  picture: ReactNode;
  onRemove: () => void;
}

/** 資料に添えるファイル 1 つ。小さい絵の下に、名前と大きさを出す。 */
export function FileTile({
  name,
  type,
  bytes,
  picture,
  onRemove,
}: FileTileProps) {
  return (
    <li className="relative min-w-0">
      {picture}
      <button
        type="button"
        aria-label={`${name} を外す`}
        title="外す"
        onClick={onRemove}
        className="group absolute top-0.5 right-0.5 grid size-10 place-content-center rounded-full"
      >
        {/* 絵を隠しすぎないように、押せる範囲より小さく見せる */}
        <span className="grid size-8 place-content-center rounded-full bg-panel/90 shadow-sm group-hover:bg-panel">
          <Trash2 aria-hidden="true" className="size-4" />
        </span>
      </button>
      <p title={name} className="mt-1.5 truncate text-sm">
        {name}
      </p>
      <p className="flex justify-between gap-2 text-foreground/70 text-xs">
        <span>{FILE_KINDS[type]}</span>
        <span>{describeSize(bytes)}</span>
      </p>
    </li>
  );
}
