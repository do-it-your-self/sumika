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
let messages: InquiryMessageDetail[];
let sent: string[];
let isRefused: boolean;

function message(
  id: number,
  sender: InquiryMessageDetail["sender"],
  body: string,
): InquiryMessageDetail {
  return { id, sender, body, created_at: "2026-01-01T00:00:00Z" };
}

beforeEach(() => {
  messages = [];
  sent = [];
  isRefused = false;
  client.setConfig({
    baseUrl: "http://localhost",
    fetch: async (input) => {
      const request = input as Request;
      expect(new URL(request.url).pathname).toBe(
        "/api/properties/7/inquiry-messages",
      );
      if (request.method === "GET") return Response.json(messages);
      const { body } = await request.json();
      sent.push(body);
      if (isRefused) {
        const detail = "URL が使えないか、パスワードが違います";
        return Response.json({ detail }, { status: 404 });
      }
      const added = message(messages.length + 1, "viewer", body);
      messages = [...messages, added];
      return Response.json(added, { status: 201 });
    },
  });
});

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
  await press("AI チャットに戻る");
  expect(screen.getByRole("button", { name: "担当者とのやり取りを見る" })).toBe(
    document.activeElement,
  );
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
  await press("AI チャットに戻る");
  await press("担当者から返信があります");
  await user.type(input(), "ありがとうございます");
  await press("送信");
  await waitFor(() => expect(input().value).toBe(""));
  await press("AI チャットに戻る");
  screen.getByRole("button", { name: "担当者とのやり取りを見る" });
});

test("問い合わせのボタンをもう一度押すと、AI とのチャットに戻る", async () => {
  open();
  await press("担当者に問い合わせる");
  const pressed = screen.getByRole("button", { name: "担当者に問い合わせる" });
  expect(pressed.ariaPressed).toBe("true");

  await user.click(pressed);

  expect(screen.queryByRole("textbox")).toBeNull();
  expect(pressed.ariaPressed).toBe("false");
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
  await press("AI チャットに戻る");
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
