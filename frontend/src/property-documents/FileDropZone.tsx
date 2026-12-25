import { type ChangeEvent, useEffect, useEffectEvent } from "react";
import { FILE_KINDS } from "./file-kinds";

interface FileDropZoneProps {
  onChoose: (files: File[]) => void;
  /** ファイルを受け取らない */
  disabled: boolean;
}

/** ファイルを選ぶ所。押して選ぶほかに、画面のどこにドラッグしても受け取る。 */
export function FileDropZone({ onChoose, disabled }: FileDropZoneProps) {
  // 枠を外れた所に落とすと、ブラウザーがそのファイルを開いて、書きかけの資料が消える。
  // 画面のどこに落としても、ここで受け取る
  const receive = useEffectEvent((event: DragEvent) => {
    if (!event.dataTransfer?.types.includes("Files")) return;
    event.preventDefault();
    if (event.type === "drop" && !disabled) {
      onChoose([...event.dataTransfer.files]);
    }
  });

  useEffect(() => {
    const listener = (event: DragEvent) => receive(event);
    window.addEventListener("dragover", listener);
    window.addEventListener("drop", listener);
    return () => {
      window.removeEventListener("dragover", listener);
      window.removeEventListener("drop", listener);
    };
  }, []);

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
