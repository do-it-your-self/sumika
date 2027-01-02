// @vitest-environment jsdom

import { QueryClientProvider } from "@tanstack/react-query";
import {
  act,
  cleanup,
  createEvent,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import type { AnswerEvent, ChatMessagePage, DocumentPage } from "../../src/api";
import { client } from "../../src/api/client.gen";
import { HouseChat } from "../../src/house-chat/HouseChat";
import { createQueryClient } from "../../src/query-client";

const user = userEvent.setup();
const requests: Request[] = [];
const visited: number[] = [];
const befores: (string | null)[] = [];
let newest: ChatMessagePage;
let older: ChatMessagePage;
/** 一覧の一番上が見えたことにする */
let showTop: () => void;
const START = { x: 1, y: 1.5, z: 2, yaw: 0, pitch: 0 };
const viewpointRef = { current: START };
let answer: ReadableStreamDefaultController<Uint8Array>;

beforeEach(() => {
  requests.length = 0;
  befores.length = 0;
  newest = { messages: [], has_earlier: false };
  older = { messages: [], has_earlier: false };
  vi.stubGlobal(
    "IntersectionObserver",
    class {
      constructor(callback: (entries: { isIntersecting: boolean }[]) => void) {
        showTop = () => callback([{ isIntersecting: true }]);
      }
      observe() {}
      disconnect() {}
    },
  );
  vi.stubGlobal("matchMedia", () => ({ matches: true }));
  client.setConfig({
    baseUrl: "http://localhost",
    fetch: async (request) => {
      const { pathname, searchParams } = new URL((request as Request).url);
      if (pathname.endsWith("/chat-messages")) {
        const before = searchParams.get("before");
        befores.push(before);
        if (before === null) return Response.json(newest);
        return Response.json(older);
      }
      if (
        pathname.endsWith("/inquiry-messages") ||
        pathname.endsWith("/memos")
      ) {
        return Response.json([]);
      }
      requests.push(request as Request);
      const body = new ReadableStream<Uint8Array>({
        start(controller) {
          answer = controller;
        },
      });
      return new Response(body);
    },
  });
  visited.length = 0;
  viewpointRef.current = START;
  const buttonPlace = document.body.appendChild(document.createElement("div"));
  render(
    <QueryClientProvider client={createQueryClient()}>
      <HouseChat
        propertyId={7}
        viewpointRef={viewpointRef}
        onVisitObject={(id) => visited.push(id)}
        buttonPlace={buttonPlace}
        hasToolPanel={false}
        isFront={false}
        onFrontChange={() => {}}
      />
    </QueryClientProvider>,
    { wrapper: MemoryRouter },
  );
  // たたんだ状態で始まるので、開いてから試す
  expect(screen.queryByRole("textbox")).toBeNull();
  fireEvent.click(chatButton());
});

afterEach(() => {
  cleanup();
  document.body.replaceChildren();
  client.setConfig({ auth: undefined });
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

/** 質問を送り、API に届くまで待つ。 */
async function ask(question: string) {
  const earlier = requests.length;
  await user.type(screen.getByRole("textbox"), `${question}{Enter}`);
  await waitFor(() => expect(requests).toHaveLength(earlier + 1));
}

function receive(...events: AnswerEvent[]) {
  for (const event of events) {
    answer.enqueue(
      new TextEncoder().encode(`data: ${JSON.stringify(event)}\n\n`),
    );
  }
}

test("答えを届いた所から出し、段落を書き終えたら根拠の札を出す", async () => {
  await ask("窓の幅は？");
  expect(screen.getByText("答えを考えています")).toBeTruthy();

  receive(
    { type: "answer_text", paragraph: 0, text: "約 2.00 m です。" },
    {
      type: "answer_basis",
      paragraph: 0,
      basis: {
        type: "fact",
        fact_id: 1,
        name: "窓の幅",
        source: "measured_3dgs",
        objects: [{ object_id: 12, name: "窓 3" }],
      },
    },
  );
  await screen.findByText("約 2.00 m です。");
  expect(screen.queryByText("答えを考えています")).toBeNull();
  expect(screen.queryByText("測った値：窓の幅")).toBeNull();

  receive({ type: "answer_text", paragraph: 1, text: "高さは分かりません。" });
  await screen.findByText("測った値：窓の幅");
  await user.click(screen.getByRole("button", { name: "窓 3 の場所へ移る" }));
  expect(visited).toEqual([12]);
});

test("新しい分を出し、一番上が見えたら、前の分を足す", async () => {
  cleanup();
  befores.length = 0;
  newest = {
    messages: [
      {
        id: 8,
        role: "user",
        body: "高さは？",
        circled: null,
        created_at: "2027-01-02T15:35:00Z",
      },
      {
        id: 9,
        role: "assistant",
        paragraphs: [{ text: "約 1 m です。", bases: [] }],
        created_at: "2027-01-02T15:36:00Z",
      },
    ],
    has_earlier: true,
  };
  older = {
    messages: [
      {
        id: 6,
        role: "user",
        body: "窓の幅は？",
        circled: null,
        created_at: "2027-01-01T15:35:00Z",
      },
      {
        id: 7,
        role: "assistant",
        paragraphs: [{ text: "約 2 m です。", bases: [] }],
        created_at: "2027-01-01T15:36:00Z",
      },
    ],
    has_earlier: false,
  };
  render(
    <QueryClientProvider client={createQueryClient()}>
      <HouseChat
        propertyId={7}
        viewpointRef={viewpointRef}
        onVisitObject={() => {}}
        buttonPlace={null}
        hasToolPanel={false}
        isFront={false}
        onFrontChange={() => {}}
      />
    </QueryClientProvider>,
    { wrapper: MemoryRouter },
  );
  expect(await screen.findByText("高さは？")).toBeTruthy();
  expect(screen.queryByText("窓の幅は？")).toBeNull();
  expect(shownTimes()).toEqual([
    "2027-01-02T15:35:00Z",
    "2027-01-02T15:36:00Z",
  ]);

  act(() => showTop());

  expect(await screen.findByText("窓の幅は？")).toBeTruthy();
  expect(befores).toEqual([null, "8"]);
  expect(screen.queryByText("読み込んでいます")).toBeNull();
});

test("質問した日時は送ったときに、答えた日時は答えが届いてから出す", async () => {
  const before = Date.now();
  await ask("窓の幅は？");
  expect(shownTimes()).toHaveLength(1);
  expect(Date.parse(shownTimes()[0])).toBeGreaterThanOrEqual(before);

  receive({ type: "answer_text", paragraph: 0, text: "約 2.00 m です。" });
  await screen.findByText("約 2.00 m です。");
  expect(shownTimes()).toHaveLength(2);
});

test("続けて質問すると、そのときの視点も送る", async () => {
  await ask("窓の幅は？");
  receive({
    type: "answer_end",
    answer: "約 2.00 m です。",
    suggests_inquiry: false,
  });
  viewpointRef.current = { ...START, x: 4 };
  await user.type(screen.getByRole("textbox"), "高さは？");
  await waitFor(() => expect(sendButton().disabled).toBe(false));
  await user.click(sendButton());
  await waitFor(() => expect(requests).toHaveLength(2));

  expect(requests[1].url).toBe("http://localhost/api/properties/7/chat");
  expect(await requests[1].json()).toEqual({
    question: "高さは？",
    viewpoint: { ...START, x: 4 },
  });
});

test("答えている間は、次の質問を送らず、書いた文を残す", async () => {
  await ask("窓の幅は？");

  await user.type(screen.getByRole("textbox"), "高さは？{Enter}");

  expect(requests).toHaveLength(1);
  expect(sendButton().disabled).toBe(true);
  expect(screen.getByRole<HTMLTextAreaElement>("textbox").value).toBe(
    "高さは？",
  );
});

test("文字の変換を決める Enter では送らず、Shift + Enter では改行する", async () => {
  const question = screen.getByRole<HTMLTextAreaElement>("textbox");
  await user.type(question, "窓の幅は？");

  // 2 つ目は、変換中だと知らせないブラウザーの Enter
  for (const converting of [{ isComposing: true }, { keyCode: 229 }]) {
    const enter = createEvent.keyDown(question, {
      key: "Enter",
      ...converting,
    });
    fireEvent(question, enter);
    // 止めると、変換が決まらない
    expect(enter.defaultPrevented).toBe(false);
  }
  await user.type(question, "{Shift>}{Enter}{/Shift}高さは？");
  expect(question.value).toBe("窓の幅は？\n高さは？");
  expect(requests).toHaveLength(0);

  await user.type(question, "{Enter}");
  await waitFor(() => expect(requests).toHaveLength(1));
});

test("質問の例を続けて 2 回押しても、1 回だけ送る", async () => {
  const example = await screen.findByRole("button", { name: "窓の大きさは？" });
  example.click();
  example.click();

  await waitFor(() => expect(requests).toHaveLength(1));
  await screen.findByText("答えを考えています");
  expect(requests).toHaveLength(1);
});

test("答えが途中で切れたら、同じ質問をもう一度送れる", async () => {
  await ask("窓の幅は？");
  receive({ type: "answer_text", paragraph: 0, text: "約 2" });
  answer.close();

  await user.click(
    await screen.findByRole("button", { name: "もう一度質問する" }),
  );
  await waitFor(() => expect(requests).toHaveLength(2));

  expect(await requests[1].json()).toEqual({
    question: "窓の幅は？",
    viewpoint: START,
  });
  expect(screen.getAllByText("窓の幅は？")).toHaveLength(1);
  expect(screen.queryByText("約 2")).toBeNull();
});

test("ログインの期限を延ばせず、質問を送れなかったときも、もう一度質問できる", async () => {
  vi.spyOn(console, "error").mockImplementation(() => {});
  client.setConfig({
    auth: () => Promise.reject(new TypeError("Failed to fetch")),
  });
  await user.type(screen.getByRole("textbox"), "窓の幅は？{Enter}");
  const askAgain = await screen.findByRole("button", {
    name: "もう一度質問する",
  });
  expect(requests).toHaveLength(0);

  client.setConfig({ auth: undefined });
  await user.click(askAgain);

  await waitFor(() => expect(requests).toHaveLength(1));
});

test("答えを止めると、届いた所まで残し、すぐに次の質問を送れる", async () => {
  await ask("窓の幅は？");
  receive({ type: "answer_text", paragraph: 0, text: "約 2" });
  await screen.findByText("約 2");

  await user.click(screen.getByRole("button", { name: "止める" }));

  expect(requests[0].signal.aborted).toBe(true);
  expect(screen.getByText("約 2")).toBeTruthy();
  expect(screen.getByText("答えを止めました。")).toBeTruthy();

  await ask("高さは？");
  expect(await requests[1].json()).toEqual({
    question: "高さは？",
    viewpoint: START,
  });
  expect(screen.getByText("答えを考えています")).toBeTruthy();
});

test("質問を送る準備が終わらないときも、止めて、次の質問を送れる", async () => {
  client.setConfig({ auth: () => new Promise(() => {}) });
  await user.type(screen.getByRole("textbox"), "窓の幅は？{Enter}");
  await user.click(await screen.findByRole("button", { name: "止める" }));

  client.setConfig({ auth: undefined });
  await ask("高さは？");

  expect(screen.getByText("答えを考えています")).toBeTruthy();
});

test("次の質問をしたら、前の失敗を送り直すボタンは消える", async () => {
  await ask("窓の幅は？");
  receive({ type: "answer_failure", reason: "busy" });
  await screen.findByRole("button", { name: "もう一度質問する" });

  await ask("高さは？");

  expect(screen.queryByRole("button", { name: "もう一度質問する" })).toBeNull();
});

test("チャットをたたんで開いても、会話が残る", async () => {
  await ask("窓の幅は？");
  await user.click(screen.getByRole("button", { name: "チャットをたたむ" }));
  expect(screen.queryByRole("textbox")).toBeNull();

  receive({ type: "answer_text", paragraph: 0, text: "約 2.00 m です。" });
  await user.click(chatButton());

  await screen.findByText("約 2.00 m です。");
});

test("ツールバーのボタンで、開いたりたたんだりする", async () => {
  expect(chatButton().ariaPressed).toBe("true");

  await user.click(chatButton());
  expect(chatButton().ariaPressed).toBe("false");
  expect(screen.queryByRole("textbox")).toBeNull();
});

/** メモのノートを出している内見の、右の列と同じように、広げる方を覚える。 */
function ChatBesideNote({ buttonPlace }: { buttonPlace: HTMLElement }) {
  const [isFront, setIsFront] = useState(false);
  return (
    <>
      <button type="button" onClick={() => setIsFront(false)}>
        ノートを広げる
      </button>
      <HouseChat
        propertyId={7}
        viewpointRef={viewpointRef}
        onVisitObject={() => {}}
        buttonPlace={buttonPlace}
        hasToolPanel
        isFront={isFront}
        onFrontChange={setIsFront}
      />
    </>
  );
}

test("ノートを広げると、チャットは見出しだけになり、押すと広がる", async () => {
  cleanup();
  const buttonPlace = document.body.appendChild(document.createElement("div"));
  render(
    <QueryClientProvider client={createQueryClient()}>
      <ChatBesideNote buttonPlace={buttonPlace} />
    </QueryClientProvider>,
    { wrapper: MemoryRouter },
  );
  await user.click(chatButton());
  expect(screen.getByRole("textbox")).toBeTruthy();

  await user.click(screen.getByRole("button", { name: "ノートを広げる" }));
  expect(screen.queryByRole("textbox")).toBeNull();
  await user.click(screen.getByRole("button", { name: "チャットを広げる" }));
  expect(screen.getByRole("textbox")).toBeTruthy();

  // 見出しだけの間は、ツールバーのボタンを押しても閉じない
  await user.click(screen.getByRole("button", { name: "ノートを広げる" }));
  await user.click(chatButton());
  expect(screen.getByRole("textbox")).toBeTruthy();
  expect(chatButton().ariaPressed).toBe("true");
});

test("チャットが家を覆う狭い画面では、答えの物へ移ると、チャットをたたむ", async () => {
  await ask("窓の幅は？");
  receive(
    {
      type: "answer_basis",
      paragraph: 0,
      basis: {
        type: "fact",
        fact_id: 1,
        name: "窓の幅",
        source: "measured_3dgs",
        objects: [{ object_id: 12, name: "窓 3" }],
      },
    },
    { type: "answer_text", paragraph: 0, text: "約 2.00 m です。" },
    { type: "answer_end", answer: "約 2.00 m です。", suggests_inquiry: false },
  );
  vi.stubGlobal("matchMedia", () => ({ matches: false }));
  await user.click(
    await screen.findByRole("button", { name: "窓 3 の場所へ移る" }),
  );

  expect(visited).toEqual([12]);
  expect(screen.queryByRole("textbox")).toBeNull();
});

test("選んでいたボタンが消えたら、答えの一覧を選び、続けてキーボードで操作できる", async () => {
  const log = screen.getByRole("log");
  (await screen.findByRole("button", { name: "窓の大きさは？" })).focus();
  await user.keyboard("{Enter}");
  await screen.findByText("答えを考えています");
  expect(document.activeElement).toBe(log);

  screen.getByRole("button", { name: "止める" }).focus();
  receive({ type: "answer_failure", reason: "busy" });
  const askAgain = await screen.findByRole("button", {
    name: "もう一度質問する",
  });
  expect(document.activeElement).toBe(log);

  askAgain.focus();
  await user.keyboard("{Enter}");
  await waitFor(() => expect(requests).toHaveLength(2));
  expect(document.activeElement).toBe(log);
});

test("質問の欄で送ったあとも、質問の欄を選んだままにする", async () => {
  await ask("窓の幅は？");

  expect(document.activeElement).toBe(screen.getByRole("textbox"));
});

test("画面を離れたら、答えの残りを受け取らない", async () => {
  await ask("窓の幅は？");
  cleanup();

  expect(requests[0].signal.aborted).toBe(true);
});

/** 資料を根拠にした答えを受け取る。page は、会社の人にだけ届く。 */
async function receiveFromDocument(page: DocumentPage | null) {
  await ask("給湯器は？");
  receive(
    {
      type: "answer_basis",
      paragraph: 0,
      basis: { type: "document", document_id: 1, title: "設備", page },
    },
    { type: "answer_text", paragraph: 0, text: "2021 年に設置しました。" },
    {
      type: "answer_end",
      answer: "2021 年に設置しました。",
      suggests_inquiry: false,
    },
  );
  answer.close();
  await screen.findByText(/物件資料：設備/);
}

const PAGE = { page_id: 5, file_name: "設備.pdf", page_number: 2 };

test("札を押すと元のページを出し、閉じると札に戻る", async () => {
  // jsdom には、この 2 つが無い
  URL.createObjectURL = () => "blob:page";
  URL.revokeObjectURL = () => {};
  await receiveFromDocument(PAGE);
  client.setConfig({
    fetch: async (request) => {
      requests.push(request as Request);
      return new Response("page", {
        headers: { "Content-Type": "image/jpeg" },
      });
    },
  });
  const label = screen.getByRole("button", {
    name: "物件資料：設備 2 ページ目",
  });

  await user.click(label);

  const image = await screen.findByRole("img", { name: "設備.pdf 2 ページ目" });
  await waitFor(() => expect(image.getAttribute("src")).toBe("blob:page"));
  expect(requests[1].url).toBe(
    "http://localhost/api/companies/me/property-document-pages/5/image",
  );

  await user.keyboard("{Escape}");
  expect(screen.queryByRole("img")).toBeNull();
  expect(document.activeElement).toBe(label);
});

test("元のページが消えていたら、理由を出す", async () => {
  await receiveFromDocument(PAGE);
  client.setConfig({
    fetch: async () =>
      Response.json({ detail: "ページが見つかりません" }, { status: 404 }),
  });

  await user.click(screen.getByRole("button", { name: /物件資料：設備/ }));

  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe("ページが見つかりません");
});

test("元のページを見られない人の札は、押せない", async () => {
  await receiveFromDocument(null);

  expect(screen.queryByRole("button", { name: /物件資料/ })).toBeNull();
});

/** 一覧に出ている日時。上から順。たたんでいても読む。 */
function shownTimes() {
  const times = screen
    .getByRole("log", { name: "質問と答え", hidden: true })
    .querySelectorAll("time");
  return Array.from(times, ({ dateTime }) => dateTime);
}

function chatButton() {
  return screen.getByRole<HTMLButtonElement>("button", { name: "チャット" });
}

function sendButton() {
  return screen.getByRole<HTMLButtonElement>("button", { name: "送信" });
}

test("答えきれなかった質問を、問い合わせの入力欄に入れ、書きかけの文は残す", async () => {
  await ask("駅まで何分？");
  receive({ type: "answer_text", paragraph: 0, text: "分かりません。" });
  await screen.findByText("分かりません。");
  expect(screen.queryByRole("button", { name: "問い合わせる" })).toBeNull();
  receive({
    type: "answer_end",
    answer: "分かりません。",
    suggests_inquiry: true,
  });
  const inquire = await screen.findByRole("button", { name: "問い合わせる" });
  await user.click(inquire);

  const field = screen.getByRole<HTMLTextAreaElement>("textbox", {
    name: "担当者に聞きたいこと",
  });
  expect(field.value).toBe("駅まで何分？");
  expect(document.activeElement).toBe(field);
  // 押しただけでは送らない
  expect(requests).toHaveLength(1);

  await user.clear(field);
  await user.type(field, "見学したいです。");
  for (let count = 0; count < 2; count++) {
    await user.click(screen.getByRole("button", { name: "AI チャット" }));
    await user.click(screen.getByRole("button", { name: "問い合わせる" }));
  }
  expect(field.value).toBe("見学したいです。\n駅まで何分？");
});

test("次の質問をしたら、前の答えでは問い合わせを勧めない", async () => {
  await ask("駅まで何分？");
  receive(
    { type: "answer_text", paragraph: 0, text: "分かりません。" },
    { type: "answer_end", answer: "分かりません。", suggests_inquiry: true },
  );
  await screen.findByRole("button", { name: "問い合わせる" });
  await ask("窓の幅は？");

  expect(screen.queryByRole("button", { name: "問い合わせる" })).toBeNull();
});

test("問い合わせないを押すと、勧める表示が消える", async () => {
  await ask("日当たりは？");
  receive(
    { type: "answer_text", paragraph: 0, text: "この質問にはお答えできません" },
    { type: "answer_end", answer: "【担当者へ】", suggests_inquiry: true },
  );
  await user.click(
    await screen.findByRole("button", { name: "問い合わせない" }),
  );

  expect(screen.queryByRole("button", { name: "問い合わせる" })).toBeNull();
  expect(
    screen.queryByText("質問の内容をそのまま問い合わせますか？"),
  ).toBeNull();
  expect(screen.getByText("この質問にはお答えできません")).toBeTruthy();
});

test("一般の知識の札は、資料なども根拠にした答えにだけ付ける", async () => {
  await ask("複層ガラスとは？");
  receive(
    { type: "answer_text", paragraph: 0, text: "断熱に効くガラスです。" },
    {
      type: "answer_basis",
      paragraph: 0,
      basis: { type: "general_knowledge" },
    },
    { type: "answer_text", paragraph: 1, text: "この家にもあります。" },
  );
  await screen.findByText("この家にもあります。");
  expect(screen.queryByText("一般知識で補足")).toBeNull();

  receive(
    {
      type: "answer_basis",
      paragraph: 1,
      basis: { type: "document", document_id: 1, title: "仕様書", page: null },
    },
    { type: "answer_end", answer: "", suggests_inquiry: false },
  );
  expect(await screen.findByText("一般知識で補足")).toBeTruthy();
  expect(screen.getByText("物件資料：仕様書")).toBeTruthy();
});

test("答えを作れなかったときは、問い合わせを勧めず、もう一度質問できる", async () => {
  await ask("窓の幅は？");
  receive({ type: "answer_failure", reason: "busy" });

  expect((await screen.findByRole("alert")).textContent).toBe(
    "回答が作成できませんでした。\n通信状況の確認や、ブラウザの設定を確認してください。",
  );
  expect(screen.getByRole("button", { name: "もう一度質問する" })).toBeTruthy();
  expect(screen.queryByRole("button", { name: "問い合わせる" })).toBeNull();
});
