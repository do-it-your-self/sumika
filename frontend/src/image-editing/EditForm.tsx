import { type SubmitEvent, useState } from "react";
import { SendButton } from "../send-button/SendButton";

const MAX_INSTRUCTION_LENGTH = 500;

interface EditFormProps {
  /** 変える前の画像の URL */
  picture: string;
  /** 変える所を囲んである */
  isCircled: boolean;
  isCreating: boolean;
  /** 前に作れなかった理由 */
  failure?: string;
  onCreate: (instruction: string) => void;
}

/** どう変えるかを打って、画像を作る欄。 */
export function EditForm({
  picture,
  isCircled,
  isCreating,
  failure,
  onCreate,
}: EditFormProps) {
  const [instruction, setInstruction] = useState("");

  function create(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    onCreate(instruction.trim());
  }

  return (
    <form onSubmit={create} className="grid gap-3">
      <img
        src={picture}
        alt="変える前の画像"
        className="h-16 max-w-32 rounded-lg object-contain"
      />
      <div className="flex items-end gap-2">
        <textarea
          aria-label="どう変えるか"
          placeholder="例：囲んだ所に、グレーの 2 人掛けソファを置いて"
          rows={2}
          maxLength={MAX_INSTRUCTION_LENGTH}
          readOnly={isCreating}
          value={instruction}
          onChange={(event) => setInstruction(event.target.value)}
          // 文字が 16px より小さいと、iPhone では、押したときに画面が拡大される
          className="field-sizing-content max-h-40 min-h-16 min-w-0 flex-1 resize-none rounded-lg bg-field px-3.5 py-2.5 text-base placeholder:text-foreground/60 read-only:opacity-60"
        />
        <SendButton
          label="画像を作る"
          disabled={isCreating || !isCircled || instruction.trim() === ""}
        />
      </div>
      {failure && !isCreating && (
        <p role="alert" className="text-alert">
          {failure}
        </p>
      )}
      {isCreating && (
        <div role="status" className="grid gap-2">
          <p>画像を作っています。2 分ほどかかることがあります</p>
          <div className="h-1 overflow-hidden rounded-full bg-field">
            <div className="h-full w-1/3 animate-sweep rounded-full bg-accent" />
          </div>
        </div>
      )}
    </form>
  );
}
