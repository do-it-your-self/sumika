import { ArrowUp } from "lucide-react";
import { type SubmitEvent, useState } from "react";
import {
  COMPOSER_BOX,
  COMPOSER_SEND,
  COMPOSER_TEXT,
  ComposerTray,
} from "../composer-tray/ComposerTray";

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

/** どう変えるかを打って、画像を作る欄。チャットと同じく、入力欄を下に置き、上に変える前の画像を大きく出す。 */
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
    <form onSubmit={create} className="flex min-h-0 flex-1 flex-col">
      <div className="grid min-h-0 flex-1 content-start gap-3 overflow-y-auto px-4 pb-3">
        <figure className="grid gap-1.5">
          <figcaption className="font-bold">Before</figcaption>
          <img
            src={picture}
            alt="変える前の画像"
            className="w-full rounded-lg object-contain"
          />
        </figure>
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
      </div>
      <ComposerTray>
        <div className={COMPOSER_BOX}>
          <textarea
            aria-label="どう変えるか"
            placeholder="例：囲んだ所に、グレーの 2 人掛けソファを置いて"
            rows={1}
            maxLength={MAX_INSTRUCTION_LENGTH}
            readOnly={isCreating}
            value={instruction}
            onChange={(event) => setInstruction(event.target.value)}
            className={`${COMPOSER_TEXT} read-only:opacity-60`}
          />
          <button
            type="submit"
            aria-label="画像を作る"
            title="画像を作る"
            disabled={isCreating || !isCircled || instruction.trim() === ""}
            className={COMPOSER_SEND}
          >
            <ArrowUp aria-hidden="true" className="size-5" />
          </button>
        </div>
      </ComposerTray>
    </form>
  );
}
