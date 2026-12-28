import { useMutation } from "@tanstack/react-query";
import { type SubmitEvent, useEffect, useRef, useState } from "react";
import { TextField } from "../form-fields/TextField";
import { readReason } from "../property-documents/explain-failure";
import { checkPassword, type OpenedLink } from "./check-password";

interface PasswordFormProps {
  token: string;
  onOpen: (opened: OpenedLink) => void;
}

/** 内見用の URL を開いた人が、不動産会社から受け取ったパスワードを入力するフォーム。 */
export function PasswordForm({ token, onOpen }: PasswordFormProps) {
  const checking = useMutation({
    mutationFn: (password: string) => checkPassword(token, password),
    onSuccess: onOpen,
  });
  const [isMalformed, setIsMalformed] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);
  useEffect(() => inputRef.current?.focus(), []);

  function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    if (checking.isPending) return;
    const form = new FormData(event.currentTarget);
    // 日本語入力のまま打った全角の数字も受け付ける
    const password = String(form.get("password")).normalize("NFKC").trim();
    const isFourDigits = /^[0-9]{4}$/.test(password);
    setIsMalformed(!isFourDigits);
    checking.reset();
    if (isFourDigits) checking.mutate(password);
  }

  let failure: string | undefined;
  if (checking.isError) {
    failure =
      readReason(checking.error) ??
      "確かめられませんでした。通信の状態を確かめて、もう一度試してください";
  }
  if (isMalformed) failure = "数字 4 桁で入力してください";

  return (
    <main
      data-light
      className="grid min-h-dvh place-items-center p-4 text-foreground"
    >
      <form
        onSubmit={submit}
        className="grid w-full max-w-sm gap-5 rounded-2xl bg-panel p-8"
      >
        <h1 className="font-bold text-2xl">パスワードを入力</h1>
        <TextField
          ref={inputRef}
          label="数字 4 桁"
          name="password"
          inputMode="numeric"
          autoComplete="off"
        />
        <div className="grid gap-2">
          {/* 文が出てもボタンが動かないように、場所を空けておく */}
          <p role="alert" className="min-h-10 text-alert text-sm">
            {failure}
          </p>
          <button
            type="submit"
            disabled={checking.isPending}
            className="rounded-lg bg-accent px-5 py-3 font-bold text-background disabled:opacity-60"
          >
            内見を始める
          </button>
        </div>
      </form>
    </main>
  );
}
