// @vitest-environment jsdom
import { QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import type { InquiryMessageDetail } from "../../src/api";
import { client } from "../../src/api/client.gen";
import { InquirySwitch } from "../../src/inquiries/InquirySwitch";
import { createQueryClient } from "../../src/query-client";

const user = userEvent.setup();
const PLAN = "図面.pdf";
let messages: InquiryMessageDetail[];
let sent: string[];
let sentFiles: string[];
let isRefused: boolean;

function message(
  id: number,
  sender: InquiryMessageDetail["sender"],
  body: string,
): InquiryMessageDetail {
  return {
    id,
    sender,
    body,
    files: [],
    memos: [],
    created_at: "2026-01-01T00:00:00Z",
  };
}

// jsdom には、ダイアログを開く動きが無い
HTMLDialogElement.prototype.showModal = function showModal() {
  this.open = true;
};
URL.createObjectURL = () => "blob:file";
URL.revokeObjectURL = () => {};

beforeEach(() => {
  messages = [];
  sent = [];
  sentFiles = [];
  isRefused = false;
  client.setConfig({
    baseUrl: "http://localhost",
    fetch: async (input) => {
      const request = input as Request;
      const { pathname } = new URL(request.url);
      if (pathname === "/api/properties/7/memos") return Response.json([]);
      if (pathname === "/api/properties/7/inquiry-files/1") {
        return new Response("%PDF-", {
          headers: { "Content-Type": "application/pdf" },
        });
      }
      expect(pathname).toBe("/api/properties/7/inquiry-messages");
      if (request.method === "GET") return Response.json(messages);
      const { body, fileTypes } = await readForm(request);
      sent.push(body);
      sentFiles.push(...fileTypes);
      if (isRefused) {
        const detail = "URL が使えないか、パスワードが違います";
        return Response.json({ detail }, { status: 404 });
      }
      const added = {
        ...message(messages.length + 1, "viewer", body),
        files: fileTypes.map((content_type, index) => ({
          id: index + 1,
          original_name: PLAN,
          content_type,
          bytes: 5,
        })),
      };
      messages = [...messages, added];
      return Response.json(added, { status: 201 });
    },
  });
});

/**
 * 送られたフォームの文と、ファイルの種類。
 * jsdom のファイルは、送ると名前が消え、Request の formData() でも読めないので、送られた中身から読む。
 * 改行は、API と同じく \n にそろえる。
 */
async function readForm(request: Request) {
  const raw = await request.text();
  const body = /name="body"\r\n\r\n([\s\S]*?)\r\n--/.exec(raw)?.[1] ?? "";
  const fileTypes = [
    ...raw.matchAll(/name="files"[^\r]*\r\nContent-Type: ([^\r]+)/g),
  ].map(([, type]) => type);
  return { body: body.replaceAll("\r\n", "\n"), fileTypes };
}

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

function Chat({ isVisitor }: { isVisitor: boolean }) {
  const [isInquiring, setIsInquiring] = useState(false);
  const [buttonPlace, setButtonPlace] = useState<HTMLElement | null>(null);
  return (
    <>
      <div ref={setButtonPlace} />
      <InquirySwitch
        propertyId={7}
        isVisitor={isVisitor}
        isInquiring={isInquiring}
        onSwitch={setIsInquiring}
        buttonPlace={buttonPlace}
      >
        <p>AI とのチャット</p>
      </InquirySwitch>
    </>
  );
}

function open(isVisitor = true) {
  render(
    <QueryClientProvider client={createQueryClient()}>
      <Chat isVisitor={isVisitor} />
    </QueryClientProvider>,
  );
}

const press = (name: string) =>
  user.click(screen.getByRole("button", { name }));
const input = () => screen.getByRole<HTMLTextAreaElement>("textbox");

test("送信と、やり取りに足し、続けて押しても 1 回だけ送る", async () => {
  open();
  await press("担当者に問い合わせる");
  await user.type(input(), "駐車場は{Enter}ありますか？");
  expect(sent).toEqual([]);

  const button = screen.getByRole("button", { name: "送信" });
  button.click();
  button.click();

  await waitFor(() => expect(input().value).toBe(""));
  expect(sent).toEqual(["駐車場は\nありますか？"]);
  expect(screen.getByRole("log").textContent).toContain(
    "駐車場は\nありますか？",
  );
  await press("AI チャット");
  expect(
    screen.getByRole("button", { name: "担当者とのやり取りを見る" })
      .ariaPressed,
  ).toBe("false");
});

test("開いたときに、あとから届いた返信も出す", async () => {
  messages = [message(1, "viewer", "駐車場はありますか？")];
  open();
  await screen.findByRole("button", { name: "担当者とのやり取りを見る" });
  messages = [...messages, message(2, "company", "1 台分あります")];

  await press("担当者とのやり取りを見る");

  const reply = await screen.findByText("1 台分あります");
  expect(reply.closest("li")?.textContent).toContain("担当者");

  // 返信があることは、次に書くまで、ボタンの名前で分かる
  await press("AI チャット");
  await press("担当者から返信があります");
  await user.type(input(), "ありがとうございます");
  await press("送信");
  await waitFor(() => expect(input().value).toBe(""));
  await press("AI チャット");
  screen.getByRole("button", { name: "担当者とのやり取りを見る" });
});

test("見出しの 2 つのボタンで、AI とのチャットと問い合わせを切り替える", async () => {
  open();
  const ai = screen.getByRole("button", { name: "AI チャット" });
  const inquiring = screen.getByRole("button", {
    name: "担当者に問い合わせる",
  });
  expect([ai.ariaPressed, inquiring.ariaPressed]).toEqual(["true", "false"]);

  await user.click(inquiring);
  // 選んでいる方をもう一度押しても、切り替わらない
  await user.click(inquiring);

  expect([ai.ariaPressed, inquiring.ariaPressed]).toEqual(["false", "true"]);
  screen.getByRole("textbox");
  await user.click(ai);
  expect(screen.queryByRole("textbox")).toBeNull();
  expect([ai.ariaPressed, inquiring.ariaPressed]).toEqual(["true", "false"]);
});

test("送れなかったら、理由を出し、書いた文を残す", async () => {
  isRefused = true;
  open();
  await press("担当者に問い合わせる");
  await user.type(input(), "質問です");
  await press("送信");

  expect((await screen.findByRole("alert")).textContent).toBe(
    "URL が使えないか、パスワードが違います",
  );
  expect(input().value).toBe("質問です");

  isRefused = false;
  await press("送信");
  await waitFor(() => expect(input().value).toBe(""));
  expect(sent).toHaveLength(2);
});

test("書きかけの文は、チャットに戻っても残る", async () => {
  open();
  await press("担当者に問い合わせる");
  await user.type(input(), "書きかけ");
  await press("AI チャット");
  expect(screen.queryByRole("textbox")).toBeNull();

  await press("担当者に問い合わせる");
  expect(input().value).toBe("書きかけ");
});

test.each([true, false])(
  "同じ URL の人にも見えることを、URL から開いた人にだけ知らせる（%s）",
  async (isVisitor) => {
    open(isVisitor);
    await press("担当者に問い合わせる");

    const notice = screen.queryByText(/同じ URL を開いた人/);
    expect(notice !== null).toBe(isVisitor);
  },
);

function fileInput() {
  const found = document.querySelector<HTMLInputElement>('input[type="file"]');
  if (!found) throw new Error("ファイルを選ぶ欄がありません");
  return found;
}

test("ファイルだけを添えても送れ、送ったファイルを開ける", async () => {
  open();
  await press("担当者に問い合わせる");
  const plan = new File(["%PDF-"], PLAN, { type: "application/pdf" });
  await user.upload(fileInput(), plan);
  expect(screen.getByRole("list", { name: "添えるもの" }).textContent).toBe(
    "図面.pdf",
  );

  await press("送信");

  await waitFor(() => expect(sentFiles).toEqual(["application/pdf"]));
  expect(sent).toEqual([""]);
  await waitFor(() =>
    expect(screen.queryByRole("list", { name: "添えるもの" })).toBeNull(),
  );
  await press("図面.pdf");
  const dialog = await screen.findByRole("dialog", { name: "図面.pdf" });
  await waitFor(() =>
    expect(dialog.querySelector("iframe")?.getAttribute("src")).toBe(
      "blob:file",
    ),
  );
});

test("PDF でも画像でもないファイルは、添えずに理由を出す", async () => {
  open();
  await press("担当者に問い合わせる");
  const note = new File(["メモ"], "メモ.txt", { type: "text/plain" });

  await userEvent.setup({ applyAccept: false }).upload(fileInput(), note);

  expect(screen.getByRole("alert").textContent).toBe(
    "添えられるのは、PDF と画像（JPEG、PNG、WebP）だけです",
  );
  expect(screen.queryByRole("list", { name: "添えるもの" })).toBeNull();
  expect(screen.getByRole("button", { name: "送信" })).toHaveProperty(
    "disabled",
    true,
  );
});
