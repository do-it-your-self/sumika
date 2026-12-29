import { type SubmitEvent, useState } from "react";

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
      <div className="flex items-center gap-3">
        <img
          src={picture}
          alt="変える前の画像"
          className="h-16 max-w-32 shrink-0 rounded-lg object-contain"
        />
        <p>
          変えたい所を、家の画面にペンで囲んでください。囲むと、画像を作れます
        </p>
      </div>
      <textarea
        aria-label="どう変えるか"
        placeholder="例：囲んだ所に、グレーの 2 人掛けソファを置いて"
        rows={2}
        maxLength={MAX_INSTRUCTION_LENGTH}
        readOnly={isCreating}
        value={instruction}
        onChange={(event) => setInstruction(event.target.value)}
        // 文字が 16px より小さいと、iPhone では、押したときに画面が拡大される
        className="field-sizing-content max-h-40 min-h-16 resize-none rounded-lg bg-field px-3.5 py-2.5 text-base placeholder:text-foreground/60 read-only:opacity-60"
      />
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
      <button
        type="submit"
        disabled={isCreating || !isCircled || instruction.trim() === ""}
        className="h-11 rounded-lg bg-accent px-4 font-bold text-background disabled:opacity-60"
      >
        画像を作る
      </button>
    </form>
  );
}
