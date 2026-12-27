import {
  type KeyboardEvent,
  type RefObject,
  type SubmitEvent,
  useState,
} from "react";

interface QuestionFormProps {
  /** 前の質問に答えている間は送れない */
  isAnswering: boolean;
  inputRef: RefObject<HTMLTextAreaElement | null>;
  onAsk: (question: string) => void;
}

export function QuestionForm({
  isAnswering,
  inputRef,
  onAsk,
}: QuestionFormProps) {
  const [question, setQuestion] = useState("");
  const canSend = !isAnswering && question.trim() !== "";

  function send(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!canSend) return;
    onAsk(question.trim());
    setQuestion("");
  }

  return (
    <form onSubmit={send} className="flex items-end gap-2">
      <textarea
        ref={inputRef}
        aria-label="この家についての質問"
        placeholder="この家について質問する"
        rows={1}
        maxLength={1000}
        enterKeyHint="send"
        value={question}
        onChange={(event) => setQuestion(event.target.value)}
        onKeyDown={sendWithEnter}
        // 文字が 16px より小さいと、iPhone では、押したときに画面が拡大される
        className="field-sizing-content max-h-40 min-w-0 flex-1 resize-none rounded-lg bg-field px-3.5 py-2.5 text-base placeholder:text-foreground/60"
      />
      <button
        type="submit"
        disabled={!canSend}
        className="h-11 rounded-lg bg-accent px-4 font-bold text-background disabled:opacity-60"
      >
        送信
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
