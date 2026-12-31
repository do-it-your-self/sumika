// @vitest-environment jsdom
import { QueryClientProvider } from "@tanstack/react-query";
import {
  cleanup,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import type { InquiryRoom } from "../../src/api";
import { client } from "../../src/api/client.gen";
import { HomeMenu } from "../../src/home/HomeMenu";
import { ChatPage } from "../../src/pages/ChatPage";
import { createQueryClient } from "../../src/query-client";

const TIME = "2026-01-01T00:00:00Z";
const user = userEvent.setup();
let rooms: InquiryRoom[];
let sent: [string, string][];

function room(property_id: number, unanswered_count: number): InquiryRoom {
  const body = `質問 ${property_id}`;
  return {
    property_id,
    property_name: `物件 ${property_id}`,
    messages: [
      {
        id: property_id,
        sender: "viewer",
        body,
        files: [],
        memos: [],
        created_at: TIME,
      },
    ],
    unanswered_count,
    can_reply: true,
  };
}

beforeEach(() => {
  sent = [];
  rooms = [room(7, 2), room(8, 1)];
  client.setConfig({
    baseUrl: "http://localhost",
    fetch: async (input) => {
      const request = input as Request;
      const { pathname } = new URL(request.url);
      if (pathname === "/api/companies/me/inquiry-files/4") {
        return new Response("%PDF-", {
          headers: { "Content-Type": "application/pdf" },
        });
      }
      if (pathname === "/api/companies/me/quoted-memos/3/thumbnail") {
        return new Response("絵", {
          headers: { "Content-Type": "image/jpeg" },
        });
      }
      if (request.method === "GET") {
        expect(pathname).toBe("/api/companies/me/inquiry-rooms");
        return Response.json(rooms);
      }
      const body = String((await request.formData()).get("body"));
      sent.push([pathname, body]);
      const reply = {
        id: 100,
        sender: "company" as const,
        body,
        files: [],
        memos: [],
        created_at: TIME,
      };
      rooms = [
        {
          ...rooms[0],
          messages: [...rooms[0].messages, reply],
          unanswered_count: 1,
        },
        rooms[1],
      ];
      return Response.json(reply, { status: 201 });
    },
  });
});

afterEach(() => {
  cleanup();
  localStorage.clear();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

function open(path: string) {
  render(
    <QueryClientProvider client={createQueryClient()}>
      <MemoryRouter initialEntries={[path]}>
        <HomeMenu isCompany />
        <Routes>
          <Route path="/chat" element={<ChatPage />} />
          <Route path="/chat/:propertyId" element={<ChatPage />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

// jsdom には、ダイアログを開く動きが無い
HTMLDialogElement.prototype.showModal = function showModal() {
  this.open = true;
};
URL.createObjectURL = () => "blob:picture";
URL.revokeObjectURL = () => {};

function menuLink() {
  return screen.getByRole("link", { name: /^チャット/ });
}

test("物件を選んで返信すると、やり取りに足し、メニューの件数を減らす", async () => {
  open("/chat");
  const list = await screen.findByRole("list", { name: "物件の一覧" });
  expect(menuLink().textContent).toBe("チャット未返信 3");
  expect(screen.queryByRole("textbox")).toBeNull();

  await user.click(within(list).getByRole("link", { name: /物件 7/ }));
  await user.type(screen.getByRole("textbox"), "はい");
  const button = screen.getByRole("button", { name: "返信する" });
  button.click();
  button.click();

  const log = screen.getByRole("log");
  await waitFor(() =>
    expect(within(log).getAllByRole("listitem")).toHaveLength(2),
  );
  expect(sent).toEqual([
    ["/api/companies/me/properties/7/inquiry-replies", "はい"],
  ]);
  await waitFor(() => expect(menuLink().textContent).toBe("チャット未返信 2"));
});

test("返信を読める人がいない物件には、返信を書けない", async () => {
  rooms = [{ ...room(7, 0), can_reply: false }];
  open("/chat/7");

  expect(await screen.findByText(/返信しても相手は読めません/)).toBeTruthy();
  expect(screen.queryByRole("textbox")).toBeNull();
});

test("一般ユーザーのメニューには、チャットを出さない", () => {
  render(
    <MemoryRouter>
      <HomeMenu isCompany={false} />
    </MemoryRouter>,
  );
  expect(screen.queryByRole("link", { name: /^チャット/ })).toBeNull();
});

test("引用されたメモと添えられたファイルを、右の列に並べ、押すと開く", async () => {
  const [first] = rooms;
  const memo = {
    id: 3,
    object: {
      id: 1,
      label: { label_id: 1, name: "window", ja: "窓", kind: "window" },
    },
    text: "網戸が破れている",
    note_strokes: [],
    images: [],
    has_edited_picture: false,
    created_at: TIME,
  };
  const file = {
    id: 4,
    original_name: "見積書.pdf",
    content_type: "application/pdf",
    bytes: 5,
  };
  rooms = [
    {
      ...first,
      messages: [{ ...first.messages[0], files: [file], memos: [memo] }],
    },
  ];
  open("/chat/7");

  const sidebar = await screen.findByRole("complementary", {
    name: "メモとファイル",
  });
  within(sidebar).getByRole("button", { name: /見積書\.pdf/ });
  await user.click(within(sidebar).getByRole("button", { name: /窓のメモ/ }));

  const dialog = await screen.findByRole("dialog", { name: "窓のメモ" });
  expect(dialog.textContent).toContain("網戸が破れている");
});

test("メモもファイルも無ければ、右の列にそう出す", async () => {
  open("/chat/7");

  const sidebar = await screen.findByRole("complementary", {
    name: "メモとファイル",
  });
  expect(sidebar.textContent).toContain("まだありません");
});

test("物件の一覧をたたむと、開き直しても、たたんだままにする", async () => {
  open("/chat/7");
  const fold = await screen.findByRole("button", {
    name: "物件の一覧をたたむ",
  });
  expect(fold.getAttribute("aria-expanded")).toBe("true");

  await user.click(fold);

  const unfold = screen.getByRole("button", { name: "物件の一覧を広げる" });
  expect(unfold.getAttribute("aria-expanded")).toBe("false");
  cleanup();
  open("/chat/7");
  await screen.findByRole("button", { name: "物件の一覧を広げる" });
});

test("メモとファイルの列を閉じると、開き直すボタンを出し、開き直しても閉じたままにする", async () => {
  open("/chat/7");
  await screen.findByRole("complementary", { name: "メモとファイル" });

  await user.click(
    screen.getByRole("button", { name: "メモとファイルを閉じる" }),
  );

  expect(
    screen.queryByRole("complementary", { name: "メモとファイル" }),
  ).toBeNull();
  cleanup();
  open("/chat/7");
  await user.click(
    await screen.findByRole("button", { name: "メモとファイルを開く" }),
  );
  screen.getByRole("complementary", { name: "メモとファイル" });
});

test("仕切りを矢印キーで動かすと、メモとファイルの列の幅を変えて覚える", async () => {
  open("/chat/7");
  const divider = await screen.findByRole("separator", {
    name: "メモとファイルの列の幅",
  });
  expect(divider.getAttribute("aria-valuenow")).toBe("320");

  divider.focus();
  await user.keyboard("{ArrowLeft}{ArrowLeft}{ArrowRight}");

  expect(divider.getAttribute("aria-valuenow")).toBe("336");
  expect(localStorage.getItem("chat-attachments-width")).toBe("336");
  for (let press = 0; press < 30; press++) await user.keyboard("{ArrowLeft}");
  // 広げすぎない
  expect(divider.getAttribute("aria-valuenow")).toBe("560");
});

test("広い画面では、チャットの中のファイルを、メモとファイルの列いっぱいに開く", async () => {
  // メモとファイルの列が出る幅（1280px 以上）にする
  vi.stubGlobal("matchMedia", () => ({ matches: true }));
  const [first] = rooms;
  const file = {
    id: 4,
    original_name: "見積書.pdf",
    content_type: "application/pdf",
    bytes: 5,
  };
  rooms = [{ ...first, messages: [{ ...first.messages[0], files: [file] }] }];
  open("/chat/7");
  const log = await screen.findByRole("log");

  await user.click(within(log).getByRole("button", { name: "見積書.pdf" }));

  expect(screen.queryByRole("dialog")).toBeNull();
  const sidebar = screen.getByRole("complementary", { name: "メモとファイル" });
  within(sidebar).getByRole("heading", { name: "見積書.pdf" });
  await waitFor(() =>
    expect(sidebar.querySelector("iframe")?.getAttribute("src")).toBe(
      "blob:picture",
    ),
  );
  await user.click(
    within(sidebar).getByRole("button", { name: "メモとファイルの一覧に戻る" }),
  );
  within(sidebar).getByRole("heading", { name: "メモとファイル" });
});

test("広い画面では、引用されたメモも、メモとファイルの列いっぱいに開く", async () => {
  vi.stubGlobal("matchMedia", () => ({ matches: true }));
  const [first] = rooms;
  const memo = {
    id: 3,
    object: {
      id: 1,
      label: { label_id: 1, name: "window", ja: "窓", kind: "window" },
    },
    text: "網戸が破れている",
    note_strokes: [],
    images: [],
    has_edited_picture: false,
    created_at: TIME,
  };
  rooms = [{ ...first, messages: [{ ...first.messages[0], memos: [memo] }] }];
  open("/chat/7");
  const log = await screen.findByRole("log");

  await user.click(within(log).getByRole("button", { name: /窓のメモ/ }));

  expect(screen.queryByRole("dialog")).toBeNull();
  const sidebar = screen.getByRole("complementary", { name: "メモとファイル" });
  within(sidebar).getByRole("heading", { name: "窓のメモ" });
  expect(sidebar.textContent).toContain("網戸が破れている");
});
