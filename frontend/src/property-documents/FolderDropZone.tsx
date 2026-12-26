import { Plus } from "lucide-react";
import { type ChangeEvent, useState } from "react";
import { type Chosen, readChosen, readDropped } from "./read-folder";
import { useWindowDrop } from "./use-window-drop";

/** フォルダを選ぶ所。押して選ぶほかに、画面のどこにドラッグしても受け取る。ドラッグでは、ファイルも受け取る。 */
export function FolderDropZone({
  onChoose,
}: {
  onChoose: (chosen: Chosen) => void;
}) {
  const [problem, setProblem] = useState<string>();

  useWindowDrop(async (dropped) => {
    setProblem(undefined);
    try {
      onChoose(await readDropped(dropped));
    } catch {
      setProblem("フォルダを読めませんでした。もう一度選んでください");
    }
  });

  function chooseFromDialog({ currentTarget }: ChangeEvent<HTMLInputElement>) {
    const chosen = readChosen([...(currentTarget.files ?? [])]);
    // 同じフォルダを、もう一度選べるようにする
    currentTarget.value = "";
    setProblem(undefined);
    onChoose(chosen);
  }

  return (
    <div className="grid gap-2 max-md:order-first md:col-start-2">
      <label className="flex min-h-40 cursor-pointer items-center justify-center gap-2 rounded-2xl border-2 border-accent/50 border-dashed p-4 font-bold text-accent hover:border-accent hover:bg-panel has-focus-visible:outline-2 has-focus-visible:outline-foreground md:min-h-64">
        <Plus aria-hidden="true" className="size-5 shrink-0" />
        フォルダをアップロードする
        <input
          type="file"
          webkitdirectory=""
          // フォルダを選べないブラウザーでは、ファイルをいくつでも選べるようにする
          multiple
          onChange={chooseFromDialog}
          className="sr-only"
        />
      </label>
      <p role="alert" className="min-h-5 text-alert text-sm">
        {problem}
      </p>
    </div>
  );
}
