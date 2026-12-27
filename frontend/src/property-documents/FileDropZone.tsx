import type { ChangeEvent } from "react";
import { FILE_KINDS } from "./file-kinds";
import { useWindowDrop } from "./use-window-drop";

interface FileDropZoneProps {
  onChoose: (files: File[]) => void;
  /** ファイルを受け取らない */
  disabled: boolean;
}

/** ファイルを選ぶ所。押して選ぶほかに、画面のどこにドラッグしても受け取る。 */
export function FileDropZone({ onChoose, disabled }: FileDropZoneProps) {
  useWindowDrop(({ files }) => {
    if (!disabled) onChoose([...files]);
  });

  function chooseFromDialog({ currentTarget }: ChangeEvent<HTMLInputElement>) {
    onChoose([...(currentTarget.files ?? [])]);
    // 外したファイルを、もう一度選べるようにする
    currentTarget.value = "";
  }

  return (
    <label className="cursor-pointer break-keep rounded-lg border-2 border-foreground/30 border-dashed px-4 py-8 text-center text-foreground/70 has-focus-visible:outline-2 has-focus-visible:outline-foreground">
      ファイルを選ぶか、
      <wbr />
      ここにドラッグ
      <input
        type="file"
        multiple
        accept={Object.keys(FILE_KINDS).join()}
        onChange={chooseFromDialog}
        className="sr-only"
      />
    </label>
  );
}
