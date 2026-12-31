import { useMutation } from "@tanstack/react-query";
import { ArrowUp, Paperclip, X } from "lucide-react";
import {
  type ChangeEvent,
  type ReactNode,
  type SubmitEvent,
  useRef,
  useState,
} from "react";
import { readReason } from "../property-documents/explain-failure";
import { FileIcon } from "./Attachments";
import { ACCEPTED_TYPES, addFiles, keyOf } from "./attached-files";

/** 送る文と、添えるファイル。 */
export interface MessageDraft {
  body: string;
  files: File[];
}

interface InquiryFormProps {
  /** 入力欄の名前 */
  label: string;
  /** ボタンの名前 */
  action: string;
  onSend: (draft: MessageDraft) => Promise<unknown>;
  /** 引用するメモの li。あれば、文もファイルも無くても送れる */
  quotes?: ReactNode;
  /** ドラッグしたメモを落とせる所にするときに渡す */
  dropRef?: (element: HTMLElement | null) => void;
  /** メモを、この上まで運んでいる */
  isDropTarget?: boolean;
}

/** 問い合わせや返信を書いて送る欄。送れなかったときは、書いた文と添えたファイルを残す。 */
export function InquiryForm({
  label,
  action,
  onSend,
  quotes,
  dropRef,
  isDropTarget = false,
}: InquiryFormProps) {
  const [body, setBody] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  const [refusal, setRefusal] = useState<string>();
  const fileInputRef = useRef<HTMLInputElement>(null);
  // ボタンが押せなくなる前に 2 回押されても、1 回だけ送る
  const isSendingRef = useRef(false);
  const sending = useMutation({
    mutationFn: onSend,
    onSuccess: () => {
      setBody("");
      setFiles([]);
    },
    onSettled: () => {
      isSendingRef.current = false;
    },
  });
  const isEmpty = body.trim() === "" && files.length === 0 && !quotes;

  function send(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    if (isSendingRef.current || isEmpty) return;
    isSendingRef.current = true;
    setRefusal(undefined);
    sending.mutate({ body: body.trim(), files });
  }

  function choose(event: ChangeEvent<HTMLInputElement>) {
    const added = addFiles(files, [...(event.target.files ?? [])]);
    setFiles(added.files);
    setRefusal(added.refusal);
    // 同じファイルを外してから選び直しても、選んだことが分かるようにする
    event.target.value = "";
  }

  let failure = refusal;
  if (sending.isError) {
    failure =
      readReason(sending.error) ??
      "送れませんでした。通信の状態を確かめて、もう一度送ってください";
  }

  return (
    <form
      ref={dropRef}
      onSubmit={send}
      data-over={isDropTarget}
      className="grid gap-2 rounded-xl outline-accent outline-offset-4 data-[over=true]:outline-2"
    >
      {(quotes || files.length > 0) && (
        <ul aria-label="添えるもの" className="flex flex-wrap gap-2">
          {quotes}
          {files.map((file) => (
            <li
              key={keyOf(file)}
              className="flex max-w-full items-center gap-1.5 rounded-lg bg-field pl-3 text-sm"
            >
              <FileIcon contentType={file.type} />
              <span className="truncate">{file.name}</span>
              <button
                type="button"
                aria-label={`${file.name}を外す`}
                title="外す"
                disabled={sending.isPending}
                onClick={() =>
                  setFiles(files.filter((other) => other !== file))
                }
                className="grid size-9 shrink-0 place-items-center rounded-lg hover:bg-foreground/10"
              >
                <X aria-hidden="true" className="size-4" />
              </button>
            </li>
          ))}
        </ul>
      )}
      {/* 角の丸い枠の中に、入力欄と、添付と送信のボタンを並べる */}
      <div className="flex items-end gap-1 rounded-[28px] border border-line bg-panel py-1.5 pr-1.5 pl-5 outline-accent focus-within:outline-2">
        <input
          ref={fileInputRef}
          type="file"
          multiple
          accept={ACCEPTED_TYPES.join(",")}
          onChange={choose}
          hidden
        />
        {/* 人に届く文は取り消せないので、Enter では送らず、改行にする */}
        <textarea
          aria-label={label}
          placeholder={label}
          rows={1}
          maxLength={2000}
          value={body}
          readOnly={sending.isPending}
          onChange={(event) => setBody(event.target.value)}
          // 文字が 16px より小さいと、iPhone では、押したときに画面が拡大される
          className="field-sizing-content max-h-40 min-w-0 flex-1 resize-none self-center bg-transparent py-2 text-base outline-none placeholder:text-foreground/60"
        />
        <button
          type="button"
          aria-label="ファイルを添える"
          title="ファイルを添える"
          disabled={sending.isPending}
          onClick={() => fileInputRef.current?.click()}
          className="grid size-10 shrink-0 place-items-center rounded-full hover:bg-foreground/10"
        >
          <Paperclip aria-hidden="true" className="size-5" />
        </button>
        <button
          type="submit"
          aria-label={action}
          title={action}
          disabled={sending.isPending || isEmpty}
          className="grid size-10 shrink-0 place-items-center rounded-full bg-accent text-background disabled:bg-field disabled:text-foreground/40"
        >
          <ArrowUp aria-hidden="true" className="size-5" />
        </button>
      </div>
      {failure && (
        <p role="alert" className="text-alert text-sm">
          {failure}
        </p>
      )}
    </form>
  );
}
