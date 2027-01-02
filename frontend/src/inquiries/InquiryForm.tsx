import { useMutation } from "@tanstack/react-query";
import { ArrowUp, FileText, Paperclip, StickyNote, X } from "lucide-react";
import {
  type ChangeEvent,
  type ReactNode,
  type SubmitEvent,
  type ToggleEvent,
  useEffect,
  useId,
  useRef,
  useState,
} from "react";
import {
  COMPOSER_BOX,
  COMPOSER_SEND,
  COMPOSER_TEXT,
} from "../composer-tray/ComposerTray";
import { readReason } from "../property-documents/explain-failure";
import { FileIcon } from "./Attachments";
import { ACCEPTED_TYPES, addFiles, keyOf } from "./attached-files";

const MENU_ITEM =
  "flex items-center gap-3 rounded-xl px-3 py-2.5 text-left hover:bg-foreground/10";

/** 送る文と、添えるファイル。 */
export interface MessageDraft {
  body: string;
  files: File[];
}

/** AI チャットから渡された質問。同じ文でも、渡すたびに別のオブジェクトにする。 */
export interface PassedQuestion {
  text: string;
}

interface InquiryFormProps {
  /** 入力欄の名前 */
  label: string;
  /** ボタンの名前 */
  action: string;
  onSend: (draft: MessageDraft) => Promise<unknown>;
  /** 引用するメモの li。あれば、文もファイルも無くても送れる */
  quotes?: ReactNode;
  /** 引用するメモを選ぶ。渡すと、添えるボタンで、ファイルかメモかを選ぶ */
  onAddMemo?: () => void;
  /** 渡されると、入力欄に入れて、直せるように選ぶ */
  passedQuestion?: PassedQuestion;
}

/** 問い合わせや返信を書いて送る欄。送れなかったときは、書いた文と添えたファイルを残す。 */
export function InquiryForm({
  label,
  action,
  onSend,
  quotes,
  onAddMemo,
  passedQuestion,
}: InquiryFormProps) {
  const [body, setBody] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  const [refusal, setRefusal] = useState<string>();
  const fileInputRef = useRef<HTMLInputElement>(null);
  const textRef = useRef<HTMLTextAreaElement>(null);
  const attachRef = useRef<HTMLButtonElement>(null);
  const menuRef = useRef<HTMLDivElement>(null);
  const menuId = useId();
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

  useEffect(() => {
    if (!passedQuestion) return;
    setBody((written) => addQuestion(written, passedQuestion.text));
    textRef.current?.focus();
  }, [passedQuestion]);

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

  // 添えるボタンの真上に出す。メニューは、チャットの枠の外にはみ出してもよいように、画面の一番上の層に出る
  function placeMenu(event: ToggleEvent<HTMLDivElement>) {
    const button = attachRef.current;
    if (event.newState !== "open" || !button) return;
    const { top, right } = button.getBoundingClientRect();
    const menu = event.currentTarget;
    menu.style.bottom = `${window.innerHeight - top + 8}px`;
    menu.style.right = `${window.innerWidth - right}px`;
  }

  // 選んだら、開くダイアログやファイルの選択の後ろに残らないように、先にメニューを閉じる
  function chooseFromMenu(next: () => void) {
    menuRef.current?.hidePopover?.();
    next();
  }

  let attachLabel = "ファイルを添える";
  if (onAddMemo) attachLabel = "ファイルかメモを添える";
  let popoverTarget: string | undefined;
  if (onAddMemo) popoverTarget = menuId;

  let failure = refusal;
  if (sending.isError) {
    failure =
      readReason(sending.error) ??
      "送れませんでした。通信の状態を確かめて、もう一度送ってください";
  }

  return (
    <form onSubmit={send} className="grid gap-2">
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
      <div className={COMPOSER_BOX}>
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
          ref={textRef}
          aria-label={label}
          placeholder={label}
          rows={1}
          maxLength={2000}
          value={body}
          readOnly={sending.isPending}
          onChange={(event) => setBody(event.target.value)}
          className={COMPOSER_TEXT}
        />
        <button
          ref={attachRef}
          type="button"
          aria-label={attachLabel}
          title={attachLabel}
          disabled={sending.isPending}
          popoverTarget={popoverTarget}
          onClick={() => {
            if (!onAddMemo) fileInputRef.current?.click();
          }}
          className="grid size-10 shrink-0 place-items-center rounded-full hover:bg-foreground/10"
        >
          <Paperclip aria-hidden="true" className="size-5" />
        </button>
        {onAddMemo && (
          <div
            ref={menuRef}
            id={menuId}
            popover="auto"
            onBeforeToggle={placeMenu}
            className="inset-auto m-0 hidden min-w-44 rounded-2xl border border-line bg-panel p-1.5 text-foreground text-sm shadow-md open:grid"
          >
            <button
              type="button"
              onClick={() =>
                chooseFromMenu(() => fileInputRef.current?.click())
              }
              className={MENU_ITEM}
            >
              <FileText aria-hidden="true" className="size-5" />
              ファイルを追加
            </button>
            <button
              type="button"
              onClick={() => chooseFromMenu(onAddMemo)}
              className={MENU_ITEM}
            >
              <StickyNote aria-hidden="true" className="size-5" />
              メモを追加
            </button>
          </div>
        )}
        <button
          type="submit"
          aria-label={action}
          title={action}
          disabled={sending.isPending || isEmpty}
          className={COMPOSER_SEND}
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

/** 書きかけの文は残し、その後ろに質問を足す。もう入っている質問は、足さない。 */
function addQuestion(written: string, question: string) {
  if (written.trim() === "") return question;
  if (written.includes(question)) return written;
  return `${written}\n${question}`;
}
