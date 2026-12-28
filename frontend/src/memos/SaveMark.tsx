import { Check, Save, X } from "lucide-react";
import type { SaveState } from "./use-auto-save";

interface SaveMarkProps {
  state: SaveState;
  /** 手で残す */
  onSave: () => void;
}

/** 自動保存の様子。残せたらチェック、残せなかったら、手で残すボタンと × を出す。 */
export function SaveMark({ state, onSave }: SaveMarkProps) {
  const isStuck = state === "failed" || state === "outside";
  return (
    <div role="status" className="flex h-11 items-center gap-2">
      {state === "saved" && (
        <Check
          role="img"
          aria-label="残しました"
          className="size-6 text-accent"
        />
      )}
      {isStuck && (
        <>
          <button
            type="button"
            aria-label="残す"
            title="残す"
            onClick={onSave}
            className="grid size-11 place-content-center rounded-full bg-accent text-background"
          >
            <Save aria-hidden="true" className="size-5" />
          </button>
          <X
            role="img"
            aria-label="残せませんでした"
            className="size-6 text-alert"
          />
        </>
      )}
    </div>
  );
}
