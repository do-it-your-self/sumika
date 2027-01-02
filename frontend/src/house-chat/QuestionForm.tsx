import { ArrowUp } from "lucide-react";
import { type KeyboardEvent, type SubmitEvent, useState } from "react";
import {
  COMPOSER_BOX,
  COMPOSER_SEND,
  COMPOSER_TEXT,
} from "../composer-tray/ComposerTray";

interface QuestionFormProps {
  /** 前の質問に答えている間は送れない */
  isAnswering: boolean;
  onAsk: (question: string) => void;
}

export function QuestionForm({ isAnswering, onAsk }: QuestionFormProps) {
  const [question, setQuestion] = useState("");
  const canSend = !isAnswering && question.trim() !== "";

  function send(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!canSend) return;
    onAsk(question.trim());
    setQuestion("");
  }

  return (
    <form onSubmit={send} className={COMPOSER_BOX}>
      <textarea
        aria-label="この家についての質問"
        placeholder="この家について AI に質問する"
        rows={1}
        maxLength={1000}
        enterKeyHint="send"
        value={question}
        onChange={(event) => setQuestion(event.target.value)}
        onKeyDown={sendWithEnter}
        className={COMPOSER_TEXT}
      />
      <button
        type="submit"
        aria-label="送信"
        title="送信"
        disabled={!canSend}
        className={COMPOSER_SEND}
      >
        <ArrowUp aria-hidden="true" className="size-5" />
      </button>
    </form>
  );
}

/** Enter で送り、Shift + Enter で改行する。 */
function sendWithEnter(event: KeyboardEvent<HTMLTextAreaElement>) {
  if (event.key !== "Enter" || event.shiftKey) return;
  // 漢字への変換を決めるための Enter では送らない。229 は、変換中だと知らせないブラウザーのため
  if (event.nativeEvent.isComposing || event.keyCode === 229) return;
  event.preventDefault();
  event.currentTarget.form?.requestSubmit();
}
