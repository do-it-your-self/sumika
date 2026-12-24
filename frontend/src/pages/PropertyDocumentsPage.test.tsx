// @vitest-environment jsdom
import { QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import type { DocumentDetail } from "../api";
import { client } from "../api/client.gen";
import { createQueryClient } from "../query-client";
import { EditDocumentPage } from "./EditDocumentPage";
import { NewDocumentPage } from "./NewDocumentPage";
import { PropertyDocumentsPage } from "./PropertyDocumentsPage";

const user = userEvent.setup();
const DOCUMENTS = "/company/properties/1/documents";
const WRITTEN: DocumentDetail = {
  id: 5,
  title: "設計の理由",
  body_md: "# 梁",
};
let documents: DocumentDetail[];
/** API が受け取ったもの。例：POST /properties/1/documents */
let received: string[];
/** API が、受け取らずに返す返事。受け取ったものと同じ書き方で指定する */
let refusals: Map<string, () => Response>;

/** 資料の API の代わり。 */
async function answer(request: Request) {
  const path = new URL(request.url).pathname.replace("/api/companies/me", "");
  const call = `${request.method} ${path}`;
  if (path === "/properties") {
    return Response.json([{ id: 1, name: "見本レジデンス 101" }]);
  }
  if (request.method !== "GET") received.push(call);
  const refuse = refusals.get(call);
  if (refuse) return refuse();

  if (call === "GET /properties/1/documents") return Response.json(documents);
  if (call === "POST /properties/1/documents") {
    const created = { id: 6, ...(await request.json()) };
    documents = [...documents, created];
    return Response.json(created, { status: 201 });
  }
  const id = Number(path.split("/")[2]);
  const document = documents.find((row) => row.id === id);
  if (!document) {
    return Response.json({ detail: "資料が見つかりません" }, { status: 404 });
  }
  if (request.method === "DELETE") {
    documents = documents.filter((row) => row !== document);
    return new Response(null, { status: 204 });
  }
  Object.assign(document, await request.json());
  return Response.json(document);
}

beforeEach(() => {
  documents = [];
  received = [];
  refusals = new Map();
  client.setConfig({
    baseUrl: "http://localhost",
    fetch: (request) => answer(request as Request),
  });
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

function open(path: string) {
  render(
    <QueryClientProvider client={createQueryClient()}>
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route path="/company/properties/:propertyId/documents">
            <Route index element={<PropertyDocumentsPage />} />
            <Route path="new" element={<NewDocumentPage />} />
            <Route path=":documentId" element={<EditDocumentPage />} />
          </Route>
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

const save = () => screen.getByRole("button", { name: "保存する" });

test("資料を書くと、一覧に出る", async () => {
  open(DOCUMENTS);
  expect(await screen.findByText("書いた資料はまだありません")).toBeTruthy();
  expect(await screen.findByText("見本レジデンス 101")).toBeTruthy();
  await user.click(screen.getByRole("link", { name: "資料を書く" }));
  await user.type(screen.getByLabelText("題名"), "設計の理由");
  await user.type(screen.getByLabelText("本文（Markdown）"), "# 梁");

  await user.click(save());

  expect(await screen.findByRole("link", { name: "設計の理由" })).toBeTruthy();
  expect(received).toEqual(["POST /properties/1/documents"]);
  expect(documents[0]).toMatchObject({ title: "設計の理由", body_md: "# 梁" });
});

test("本文が無ければ、無いものとして送る", async () => {
  open(`${DOCUMENTS}/new`);
  await user.type(screen.getByLabelText("題名"), "図面");
  await user.type(screen.getByLabelText("本文（Markdown）"), " ");

  await user.click(save());

  await screen.findByRole("link", { name: "図面" });
  expect(documents[0].body_md).toBeNull();
});

test("書いた資料を直す", async () => {
  documents = [structuredClone(WRITTEN)];
  open(DOCUMENTS);
  await user.click(await screen.findByRole("link", { name: "設計の理由" }));
  expect(screen.getByLabelText("本文（Markdown）")).toHaveProperty(
    "value",
    "# 梁",
  );
  await user.clear(screen.getByLabelText("題名"));
  await user.type(screen.getByLabelText("題名"), "直した題名");

  await user.click(save());

  expect(await screen.findByRole("link", { name: "直した題名" })).toBeTruthy();
  expect(received).toEqual(["PUT /property-documents/5"]);
});

test("やめると、何も変えない", async () => {
  documents = [structuredClone(WRITTEN)];
  open(`${DOCUMENTS}/5`);
  await user.type(await screen.findByLabelText("題名"), "を直す");

  await user.click(screen.getByRole("link", { name: "やめる" }));

  expect(await screen.findByRole("link", { name: "設計の理由" })).toBeTruthy();
  expect(received).toEqual([]);
});

test("保存できなければ、API の理由を出して、入力を残す", async () => {
  refusals.set("POST /properties/1/documents", () =>
    Response.json({ detail: "物件が見つかりません" }, { status: 404 }),
  );
  open(`${DOCUMENTS}/new`);
  await user.type(screen.getByLabelText("題名"), "設計の理由");

  await user.click(save());

  expect(
    await screen.findByText("資料を保存できませんでした。物件が見つかりません"),
  ).toBeTruthy();
  expect(screen.getByLabelText("題名")).toHaveProperty("value", "設計の理由");
});

test("続けて 2 回押しても、1 回だけ送る", async () => {
  open(`${DOCUMENTS}/new`);
  await user.type(screen.getByLabelText("題名"), "設計の理由");

  save().click();
  save().click();

  await screen.findByRole("link", { name: "設計の理由" });
  expect(received).toEqual(["POST /properties/1/documents"]);
});

test("確かめてから、資料を消す", async () => {
  documents = [structuredClone(WRITTEN)];
  const confirm = vi.spyOn(window, "confirm").mockReturnValue(false);
  open(`${DOCUMENTS}/5`);
  const remove = await screen.findByRole("button", { name: "この資料を消す" });

  await user.click(remove);
  expect(received).toEqual([]);

  confirm.mockReturnValue(true);
  await user.click(remove);

  expect(await screen.findByText("書いた資料はまだありません")).toBeTruthy();
  expect(received).toEqual(["DELETE /property-documents/5"]);
});

test("ほかの会社の物件や、無い資料を開いたら、知らせる", async () => {
  open(`${DOCUMENTS}/99`);
  expect(await screen.findByText("資料が見つかりません")).toBeTruthy();
  cleanup();

  refusals.set("GET /properties/2/documents", () =>
    Response.json({ detail: "物件が見つかりません" }, { status: 404 }),
  );
  open("/company/properties/2/documents");
  expect(await screen.findByText("物件が見つかりません")).toBeTruthy();
});
