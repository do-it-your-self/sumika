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
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import type { DocumentDetail } from "../../src/api";
import { client } from "../../src/api/client.gen";
import { EditDocumentPage } from "../../src/pages/EditDocumentPage";
import { NewDocumentPage } from "../../src/pages/NewDocumentPage";
import { PropertyDocumentsPage } from "../../src/pages/PropertyDocumentsPage";
import { createQueryClient } from "../../src/query-client";

const user = userEvent.setup();
const DOCUMENTS = "/company/properties/1/documents";
const WRITTEN: DocumentDetail = {
  id: 5,
  title: "設計の理由",
  body_md: "# 梁",
  files: [
    {
      id: 8,
      original_name: "図面.pdf",
      content_type: "application/pdf",
      bytes: 9,
    },
    { id: 9, original_name: "居間.jpg", content_type: "image/jpeg", bytes: 9 },
  ],
};
// jsdom には、ダイアログを開け閉めする動きが無い
HTMLDialogElement.prototype.showModal = function showModal() {
  this.open = true;
};
HTMLDialogElement.prototype.close = function close() {
  this.open = false;
};

// jsdom には、画面を動かす仕組みが無い
const scrollIntoView = vi.fn();
Element.prototype.scrollIntoView = scrollIntoView;

/** ファイルを受け取り終えるまで待つもの */
let hold: Promise<void>;
let documents: DocumentDetail[];
/** API が受け取ったもの。例：POST /properties/1/documents */
let received: string[];
/** API が、受け取らずに返す返事。受け取ったものと同じ書き方で指定する */
let refusals: Map<string, () => Response>;
/** API に頼んだ、小さい絵 */
let thumbnails: string[];
/** 一覧の i 番目の絵を、画面に入れる */
let show: (index: number) => void;

function pdf(name: string) {
  return new File(["%PDF-"], name, { type: "application/pdf" });
}

/** 資料の API の代わり。 */
async function answer(request: Request) {
  const path = new URL(request.url).pathname.replace("/api/companies/me", "");
  const call = `${request.method} ${path}`;
  if (path === "/properties") {
    return Response.json([{ id: 1, name: "見本レジデンス 101" }]);
  }
  if (request.method !== "GET") received.push(call);
  if (path.endsWith("/thumbnail")) thumbnails.push(call);
  const refuse = refusals.get(call);
  if (refuse) return refuse();
  if (path.endsWith("/thumbnail")) {
    return new Response("絵", { headers: { "Content-Type": "image/jpeg" } });
  }

  if (call === "GET /properties/1/documents") return Response.json(documents);
  if (call === "POST /properties/1/documents") {
    const created = { id: 6, files: [], ...(await request.json()) };
    documents = [...documents, created];
    return Response.json(created, { status: 201 });
  }
  const id = Number(path.split("/")[2]);
  if (path.startsWith("/property-document-files/")) {
    for (const document of documents) {
      document.files = document.files.filter((file) => file.id !== id);
    }
    return new Response(null, { status: 204 });
  }
  const document = documents.find((row) => row.id === id);
  if (!document) {
    return Response.json({ detail: "資料が見つかりません" }, { status: 404 });
  }
  if (request.method === "DELETE") {
    documents = documents.filter((row) => row !== document);
    return new Response(null, { status: 204 });
  }
  if (request.method === "PUT") {
    Object.assign(document, await request.json());
    return Response.json(document);
  }
  await hold;
  const attached = {
    id: 10 + document.files.length,
    original_name: "添えたファイル",
    content_type: "application/pdf",
    bytes: 5,
  };
  document.files = [...document.files, attached];
  return Response.json(attached, { status: 201 });
}

beforeEach(() => {
  documents = [];
  hold = Promise.resolve();
  received = [];
  refusals = new Map();
  thumbnails = [];
  // jsdom には、この 3 つが無い
  URL.createObjectURL = vi.fn(() => "blob:picture");
  URL.revokeObjectURL = vi.fn();
  const watching: (() => void)[] = [];
  show = (index) => act(() => watching[index]());
  vi.stubGlobal(
    "IntersectionObserver",
    class {
      constructor(private callback: (entries: unknown[]) => void) {}
      observe() {
        const notice = () => this.callback([{ isIntersecting: true }]);
        watching.push(notice);
      }
      disconnect() {}
    },
  );
  client.setConfig({
    baseUrl: "http://localhost",
    fetch: (request) => answer(request as Request),
  });
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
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
const chooser = () => screen.getByLabelText(/ファイルを選ぶか/);
const fileNames = () =>
  screen
    .queryAllByRole("button", { name: /を外す$/ })
    .map((button) => button.getAttribute("aria-label")?.replace(" を外す", ""));
/** ファイルごとに、絵が出ているか */
const pictures = () =>
  screen
    .queryAllByRole("listitem")
    .map((tile) => tile.querySelector("img") !== null);

/** フォルダを選ぶ窓が返すファイル。path は、選んだフォルダからの道 */
function inFolder(path: string, type = "application/pdf") {
  const file = new File(["%PDF-"], path.split("/").at(-1) ?? "", { type });
  return Object.defineProperty(file, "webkitRelativePath", { value: path });
}

/** ドラッグしたときに、ブラウザーが渡すもの */
function fileEntry(name: string) {
  const file = (done: (file: File) => void) => done(pdf(name));
  return { name, isDirectory: false, file };
}
function folderEntry(name: string, ...batches: object[][]) {
  const createReader = () => {
    const left = [...batches, []];
    return {
      readEntries: (done: (entries?: object[]) => void) => done(left.shift()),
    };
  };
  return { name, isDirectory: true, createReader };
}
function dropEntries(...entries: object[]) {
  const items = entries.map((entry) => ({ webkitGetAsEntry: () => entry }));
  fireEvent.drop(document.body, { dataTransfer: { types: ["Files"], items } });
}

function chooseFolder(...paths: string[]) {
  fireEvent.change(screen.getByLabelText("フォルダをアップロードする"), {
    target: {
      files: paths.map((path) => {
        if (path.endsWith(".mp4")) return inFolder(path, "video/mp4");
        return inFolder(path);
      }),
    },
  });
}

const CREATE = "POST /properties/1/documents";
const ATTACH = "POST /property-documents/6/files";

test("フォルダを選ぶと、左の一覧に出して送り、フォルダの名前の資料にする", async () => {
  open(DOCUMENTS);
  await screen.findByText("資料はまだありません");
  let finish = () => {};
  hold = new Promise((resolve) => {
    finish = resolve;
  });
  chooseFolder("図面/1階.pdf", "図面/古いもの/2階.pdf", "図面/.DS_Store");

  await screen.findByText("フォルダをアップロード中");
  expect(screen.getByText("図面").closest("a")).toBeNull();
  expect(scrollIntoView).toHaveBeenCalled();
  expect(screen.queryByText("資料はまだありません")).toBeNull();

  finish();
  await screen.findByRole("link", { name: "図面" });
  expect(screen.queryByText("フォルダをアップロード中")).toBeNull();
  expect(screen.getAllByText("図面")).toHaveLength(1);
  expect(screen.queryByText(/送れなかったもの/)).toBeNull();
  expect(received).toEqual([CREATE, ATTACH, ATTACH]);
  expect(documents[0]).toMatchObject({ title: "図面", body_md: null });
});

test("送っている間に別の画面へ移って戻っても、送っていることが分かる", async () => {
  documents = [structuredClone(WRITTEN)];
  let finish = () => {};
  open(DOCUMENTS);
  await screen.findByRole("link", { name: "設計の理由" });
  hold = new Promise((resolve) => {
    finish = resolve;
  });
  chooseFolder("図面/1階.pdf");
  await waitFor(() => expect(received).toContain(ATTACH));

  await user.click(screen.getByRole("link", { name: "設計の理由" }));
  await user.click(
    await screen.findByRole("button", { name: "資料の一覧へ戻る" }),
  );
  await screen.findByText("フォルダをアップロード中");
  // 作りかけの資料を、二重に出さない
  expect(documents).toHaveLength(2);
  expect(screen.getAllByText("図面")).toHaveLength(1);

  finish();
  await screen.findByRole("link", { name: "図面" });
});

test("送れなかったファイルがあれば、残りを送ってから知らせ、閉じるまで残す", async () => {
  refusals.set(ATTACH, () => {
    refusals.clear();
    throw new TypeError("通信が切れた");
  });
  open(DOCUMENTS);
  await screen.findByText("資料はまだありません");
  chooseFolder("図面/1階.pdf", "図面/2階.pdf", "図面/内見.mp4");

  await screen.findByText("「図面」に、送れなかったものがあります");
  screen.getByText(/^「内見.mp4」は添えられません/);
  screen.getByText(/^「1階.pdf」を送れませんでした。通信の状態/);
  await screen.findByRole("link", { name: "図面" });
  expect(received).toEqual([CREATE, ATTACH, ATTACH]);

  await user.click(
    screen.getByRole("button", { name: "「図面」の知らせを閉じる" }),
  );
  expect(screen.queryByText(/送れなかったもの/)).toBeNull();
});

test("送れるファイルの無いフォルダでは、資料を作らない", async () => {
  open(DOCUMENTS);
  await screen.findByText("資料はまだありません");
  chooseFolder("動画/内見.mp4");

  await screen.findByText("PDF か画像が無いので、資料を作りませんでした");
  expect(received).toEqual([]);
});

test("資料を作れなければ、API の理由を出す", async () => {
  refusals.set(CREATE, () =>
    Response.json({ detail: "物件が見つかりません" }, { status: 404 }),
  );
  open(DOCUMENTS);
  await screen.findByText("資料はまだありません");
  chooseFolder("図面/1階.pdf");

  await screen.findByText("資料を作れませんでした。物件が見つかりません");
  expect(received).toEqual([CREATE]);
});

test("ドラッグしたフォルダを、下のフォルダの中まで読み、1 つずつ資料にする", async () => {
  open(DOCUMENTS);
  await screen.findByText("資料はまだありません");

  dropEntries(
    folderEntry(
      "設備",
      [fileEntry("1.pdf"), folderEntry("古いもの", [fileEntry("2.pdf")])],
      [fileEntry("3.pdf")],
    ),
    folderEntry("図面", [fileEntry("4.pdf")]),
  );

  await screen.findByRole("link", { name: "設備" });
  await screen.findByRole("link", { name: "図面" });
  expect(received.filter((call) => call === CREATE)).toHaveLength(2);
  expect(received.filter((call) => call.endsWith("/files"))).toHaveLength(4);
});

test.each([
  [
    "ドラッグした",
    () => dropEntries(fileEntry("図面.pdf"), fileEntry("仕様書.pdf")),
  ],
  [
    "フォルダを選べないブラウザーで選んだ",
    () =>
      fireEvent.change(screen.getByLabelText("フォルダをアップロードする"), {
        target: { files: [pdf("図面.pdf"), pdf("仕様書.pdf")] },
      }),
  ],
])("%sファイルなら、タイトルを入れる画面を開く", async (_, choose) => {
  open(DOCUMENTS);
  await screen.findByText("資料はまだありません");

  choose();

  await user.type(await screen.findByLabelText("タイトル"), "設計の理由");
  expect(fileNames()).toEqual(["図面.pdf", "仕様書.pdf"]);
  expect(received).toEqual([]);
  await user.click(save());

  await screen.findByRole("link", { name: "設計の理由" });
  expect(received).toEqual([CREATE, ATTACH, ATTACH]);
});

test("特記事項が無ければ、無いものとして送る", async () => {
  open(`${DOCUMENTS}/new`);
  await user.type(screen.getByLabelText("タイトル"), "図面");
  await user.type(screen.getByLabelText("特記事項"), " ");

  await user.click(save());

  await screen.findByRole("link", { name: "図面" });
  expect(documents[0].body_md).toBeNull();
});

test("書いた資料を直して、ファイルを外す", async () => {
  documents = [structuredClone(WRITTEN)];
  open(DOCUMENTS);
  await user.click(await screen.findByRole("link", { name: "設計の理由" }));
  expect(fileNames()).toEqual(["図面.pdf", "居間.jpg"]);
  expect(screen.getByLabelText("特記事項")).toHaveProperty("value", "# 梁");
  await user.clear(screen.getByLabelText("タイトル"));
  await user.type(screen.getByLabelText("タイトル"), "直した題名");
  await user.click(screen.getByRole("button", { name: "図面.pdf を外す" }));
  expect(fileNames()).toEqual(["居間.jpg"]);

  await user.click(save());

  expect(await screen.findByRole("link", { name: "直した題名" })).toBeTruthy();
  expect(received).toEqual([
    "PUT /property-documents/5",
    "DELETE /property-document-files/8",
  ]);
});

test("添えたファイルの小さい絵を、画面に入ったものから読み込む", async () => {
  documents = [structuredClone(WRITTEN)];
  const broken = "GET /property-document-files/8/thumbnail";
  refusals.set(broken, () =>
    Response.json({ detail: "開けません" }, { status: 415 }),
  );
  open(`${DOCUMENTS}/5`);
  await screen.findByText("居間.jpg");
  expect(thumbnails).toEqual([]);

  show(1);

  await waitFor(() => expect(pictures()).toEqual([false, true]));
  expect(thumbnails).toEqual(["GET /property-document-files/9/thumbnail"]);

  // 絵にできなければ、種類の印のまま
  show(0);
  await waitFor(() => expect(thumbnails).toContain(broken));
  expect(pictures()).toEqual([false, true]);
});

test("選んだ画像は、送る前から絵を出す", async () => {
  open(`${DOCUMENTS}/new`);
  const photo = new File(["絵"], "居間.png", { type: "image/png" });
  await user.upload(chooser(), [pdf("図面.pdf"), photo]);

  show(0);
  show(1);

  expect(pictures()).toEqual([false, true]);
  expect(thumbnails).toEqual([]);
});

const goBack = async () =>
  user.click(await screen.findByRole("button", { name: "資料の一覧へ戻る" }));

test("何も変えていなければ、確かめずに一覧へ戻る", async () => {
  documents = [structuredClone(WRITTEN)];
  open(`${DOCUMENTS}/5`);
  await goBack();

  await screen.findByRole("link", { name: "設計の理由" });
});

test.each([
  ["タイトル", () => user.type(screen.getByLabelText("タイトル"), "。")],
  ["選んだファイル", () => user.upload(chooser(), pdf("仕様書.pdf"))],
  [
    "外したファイル",
    () => user.click(screen.getByRole("button", { name: "図面.pdf を外す" })),
  ],
])("%s が消えるときは、確かめてから一覧へ戻る", async (_, change) => {
  documents = [structuredClone(WRITTEN)];
  open(`${DOCUMENTS}/5`);
  await screen.findByRole("button", { name: "図面.pdf を外す" });
  await change();
  await goBack();

  screen.getByRole("dialog", {
    name: "保存しないで、資料の一覧へ戻りますか？",
  });
  await user.click(screen.getByRole("button", { name: "入力を続ける" }));
  expect(screen.queryByRole("dialog")).toBeNull();
  await goBack();
  await user.click(screen.getByRole("link", { name: "資料の一覧へ戻る" }));

  await user.click(await screen.findByRole("link", { name: "設計の理由" }));
  expect(fileNames()).toEqual(["図面.pdf", "居間.jpg"]);
  expect(received).toEqual([]);
});

test("途中で失敗したら、もう一度押すと、残りだけを送る", async () => {
  open(`${DOCUMENTS}/new`);
  await user.type(screen.getByLabelText("タイトル"), "設計の理由");
  await user.upload(chooser(), [pdf("1.pdf"), pdf("2.pdf"), pdf("3.pdf")]);
  const attach = "POST /property-documents/6/files";
  refusals.set(attach, () => {
    // 1 つ目は受け取り、2 つ目は通信が切れる
    refusals.set(attach, () => {
      throw new TypeError("通信が切れた");
    });
    documents[0].files = [{ ...WRITTEN.files[0], original_name: "1.pdf" }];
    return Response.json(documents[0].files[0], { status: 201 });
  });

  await user.click(save());

  expect(
    await screen.findByText(/^「2.pdf」を保存できませんでした/),
  ).toBeTruthy();
  expect(fileNames()).toEqual(["1.pdf", "2.pdf", "3.pdf"]);

  refusals.clear();
  received = [];
  await user.click(save());

  await screen.findByRole("link", { name: "設計の理由" });
  expect(received).toEqual(["PUT /property-documents/6", attach, attach]);
  expect(documents).toHaveLength(1);
});

test("もう外れているファイルを外しても、保存できる", async () => {
  documents = [structuredClone(WRITTEN)];
  refusals.set("DELETE /property-document-files/8", () =>
    Response.json({ detail: "ファイルが見つかりません" }, { status: 404 }),
  );
  open(`${DOCUMENTS}/5`);
  await user.click(
    await screen.findByRole("button", { name: "図面.pdf を外す" }),
  );

  await user.click(save());

  expect(await screen.findByRole("link", { name: "設計の理由" })).toBeTruthy();
});

test("保存できなければ、API の理由を出して、入力を残す", async () => {
  refusals.set("POST /properties/1/documents", () =>
    Response.json({ detail: "物件が見つかりません" }, { status: 404 }),
  );
  open(`${DOCUMENTS}/new`);
  await user.type(screen.getByLabelText("タイトル"), "設計の理由");

  await user.click(save());

  expect(
    await screen.findByText("資料を保存できませんでした。物件が見つかりません"),
  ).toBeTruthy();
  expect(screen.getByLabelText("タイトル")).toHaveProperty(
    "value",
    "設計の理由",
  );
});

test("続けて 2 回押しても、1 回だけ送る", async () => {
  open(`${DOCUMENTS}/new`);
  await user.type(screen.getByLabelText("タイトル"), "設計の理由");

  save().click();
  save().click();

  await screen.findByRole("link", { name: "設計の理由" });
  expect(received).toEqual(["POST /properties/1/documents"]);
});

test("画面のどこに落としたファイルも受け取り、添えられないものは知らせる", async () => {
  open(`${DOCUMENTS}/new`);
  const files = [pdf("図面.pdf"), new File([""], "内見.mp4")];
  const drop = createEvent.drop(document.body, {
    dataTransfer: { types: ["Files"], files },
  });

  fireEvent(document.body, drop);

  expect(drop.defaultPrevented).toBe(true);
  await waitFor(() => expect(fileNames()).toEqual(["図面.pdf"]));
  expect(screen.getByText(/^「内見.mp4」は添えられません/)).toBeTruthy();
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

  expect(await screen.findByText("資料はまだありません")).toBeTruthy();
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
