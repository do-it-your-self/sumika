// @vitest-environment jsdom
import { QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import { BrowserRouter, MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import type { PropertyDetail, ViewingDetail } from "../../src/api";
import { client } from "../../src/api/client.gen";
import type { Destination } from "../../src/house-viewer/destination";
import type { FetchFile } from "../../src/house-viewer/download";
import type { Viewpoint } from "../../src/house-viewer/viewpoint";
import { CompanyPage } from "../../src/pages/CompanyPage";
import { CompanyPropertyPage } from "../../src/pages/CompanyPropertyPage";
import { HomePage } from "../../src/pages/HomePage";
import { ListedPropertyPage } from "../../src/pages/ListedPropertyPage";
import { ViewingPage } from "../../src/pages/ViewingPage";
import { createQueryClient } from "../../src/query-client";

const viewer = vi.hoisted(() => ({ isCompany: false }));
const readViewingQuality = vi.hoisted(() =>
  vi.fn<() => Promise<string | undefined>>(),
);
const writeViewingQuality = vi.hoisted(() =>
  vi.fn<(quality: string) => Promise<void>>(),
);
vi.mock("../../src/authentication/cognito", () => ({
  getLoggedInUser: async () => ({ email: "person@example.com", ...viewer }),
  logOut: async () => {},
  readViewingQuality,
  writeViewingQuality,
}));
// 3D は描けないので、渡された家と、立つ位置を、文字で出す
vi.mock("../../src/house-viewer/HouseViewer", async () => {
  const { useEffect, useState } = await import("react");
  return {
    default: (props: {
      fetchSplat: FetchFile;
      maxSplats: number;
      lookSensitivity: number;
      viewpointRef: { current: Viewpoint };
      destination?: Destination;
      isHeld?: boolean;
      children: (scene: object, isSwitching: boolean) => ReactNode;
    }) => {
      const [splat, setSplat] = useState("");
      useEffect(() => {
        void props
          .fetchSplat(new AbortController().signal)
          .then((response) => response.text())
          .then(setSplat);
      }, [props.fetchSplat]);
      const { x } = props.destination?.viewpoint ?? props.viewpointRef.current;
      const { splats } = props.destination ?? {};
      return (
        <>
          <p>
            {`${splat} x=${x}`}
            <span>{props.maxSplats} 粒まで</span>
            <span>感度 {props.lookSensitivity}</span>
            <span>{props.isHeld && "止まっている"}</span>
            {splats && ` 光る粒=${splats}`}
          </p>
          {props.children({}, false)}
        </>
      );
    },
  };
});

vi.mock("../../src/memos/MemoLayer", () => ({ MemoLayer: () => null }));
vi.mock("../../src/image-editing/ImageEditLayer", () => ({
  ImageEditLayer: (props: {
    onUnsavedChange: (hasUnsaved: boolean) => void;
  }) => (
    <button type="button" onClick={() => props.onUnsavedChange(true)}>
      画像を作るパネル
    </button>
  ),
}));
vi.mock("../../src/rooms/HouseMap", () => ({ HouseMap: () => null }));
vi.mock("../../src/house-chat/HouseChat", () => ({
  HouseChat: (props: {
    propertyId: number;
    onVisitObject: (objectId: number) => void;
  }) => (
    <button type="button" onClick={() => props.onVisitObject(12)}>
      チャット {props.propertyId}
    </button>
  ),
}));

const PROPERTY: PropertyDetail = {
  id: 7,
  name: "見本レジデンス 101",
  address: "見本県見本市 1-2-3",
  deal_type: "rent",
  price_yen: 98000,
  layout: "2LDK",
  floor_area_m2: 64.8,
  published: true,
  listed_at: "2026-01-01T00:00:00Z",
  scans: [],
  image_ids: [],
  categories: [],
  created_at: null,
  updated_at: null,
  overview: {},
};
const VIEWING: ViewingDetail = {
  property_name: PROPERTY.name,
  scan_key: "sample",
  start: { x: 1, y: 1.5, z: 2, yaw: 0, pitch: 0 },
};

// jsdom には、ダイアログを開け閉めする動きが無い
HTMLDialogElement.prototype.showModal = function showModal() {
  this.open = true;
};
HTMLDialogElement.prototype.close = function close() {
  this.open = false;
  this.dispatchEvent(new Event("close"));
};

/** メモの一覧に出るメモ。name は、ペンで囲んだ物の名前 */
function memoAt(propertyId: number, name: string, x: number) {
  return {
    id: propertyId,
    property_id: propertyId,
    property_name: `物件 ${propertyId}`,
    created_at: "2026-01-01T00:00:00Z",
    scene: {
      object: { id: 3, label: { label_id: 1, name, ja: name, kind: "object" } },
      text: "",
      note_strokes: [],
      images: [],
      has_edited_picture: false,
      viewpoint: { x, y: 1.5, z: 2, yaw: 0, pitch: 0 },
    },
  };
}

const answerObject = () =>
  Response.json({
    box_min: [0, 0, 0],
    box_max: [1, 1, 1],
    thumbnail: { viewer_camera: { position: [5, 1, 0] } },
  });

let answers: Record<string, () => Response>;

beforeEach(() => {
  viewer.isCompany = false;
  readViewingQuality.mockResolvedValue(undefined);
  writeViewingQuality.mockResolvedValue();
  window.scrollTo = vi.fn();
  vi.spyOn(console, "error").mockImplementation(() => {});
  answers = {
    "/api/health": () => Response.json({ database: "ok" }),
    "/api/users/me": () => Response.json({ id: 1 }),
    "/api/properties": () => Response.json([PROPERTY]),
    "/api/companies/me/properties": () =>
      Response.json([{ ...PROPERTY, published: false }]),
    "/api/properties/7/viewing": () => Response.json(VIEWING),
    "/api/properties/7/splat-location": () => Response.json({ url: null }),
    "/api/objects/12/splat-numbers-location": () =>
      Response.json({ url: null, object_number: 1 }),
    "/api/properties/7/splat": () => new Response("選んだ物件の家"),
  };
  client.setConfig({
    baseUrl: "http://localhost",
    fetch: async (request) => {
      const answer = answers[new URL((request as Request).url).pathname];
      if (!answer) throw new TypeError("つながらない");
      return answer();
    },
  });
});

afterEach(() => {
  cleanup();
  localStorage.clear();
  vi.restoreAllMocks();
});

const PAGES = (
  <Routes>
    <Route path="/" element={<HomePage />} />
    <Route path="/company" element={<CompanyPage />} />
    <Route
      path="/company/properties/:propertyId"
      element={<CompanyPropertyPage />}
    />
    <Route path="/properties/:propertyId" element={<ListedPropertyPage />} />
    <Route path="/properties/:propertyId/viewing" element={<ViewingPage />} />
  </Routes>
);

function open(path: string) {
  render(
    <QueryClientProvider client={createQueryClient()}>
      <MemoryRouter initialEntries={[path]}>{PAGES}</MemoryRouter>
    </QueryClientProvider>,
  );
}

/** ブラウザーの履歴を使って開く。もう一度呼ぶと、読み込み直したのと同じになる。 */
function openInBrowser() {
  cleanup();
  render(
    <QueryClientProvider client={createQueryClient()}>
      <BrowserRouter>{PAGES}</BrowserRouter>
    </QueryClientProvider>,
  );
}

async function clickLink(name: RegExp) {
  await userEvent.click(await screen.findByRole("link", { name }));
}

/** カードから詳細画面を開き、内見を始める。 */
async function enterFromCard() {
  await clickLink(/見本レジデンス 101/);
  await clickLink(/内見する/);
  await screen.findByText("選んだ物件の家 x=1");
}

test("物件一覧で選んだ物件の家に入り、詳細画面に戻れる", async () => {
  open("/");
  await enterFromCard();
  expect(screen.getByRole("heading").textContent).toBe("見本レジデンス 101");
  expect(screen.getByText("チャット 7")).toBeTruthy();

  await clickLink(/物件へ戻る/);
  expect(await screen.findByText("見本県見本市 1-2-3")).toBeTruthy();
  expect(screen.queryByRole("navigation", { name: "物件の設定" })).toBeNull();
});

test("会社は、公開していない自分の物件の家に入り、読み込み直しても、設定のある詳細画面に戻れる", async () => {
  viewer.isCompany = true;
  window.history.replaceState(null, "", "/company");
  openInBrowser();
  await enterFromCard();

  openInBrowser();
  await screen.findByText("選んだ物件の家 x=1");
  await clickLink(/物件へ戻る/);
  await screen.findByRole("navigation", { name: "物件の設定" });
});

test("会社も、物件一覧から入ったときは、設定の無い詳細画面に戻る", async () => {
  viewer.isCompany = true;
  open("/");
  await enterFromCard();

  await clickLink(/物件へ戻る/);
  await screen.findByText("見本県見本市 1-2-3");
  expect(screen.queryByRole("navigation", { name: "物件の設定" })).toBeNull();
});

test("内見の URL を直接開いたときは、物件一覧に戻れる", async () => {
  open("/properties/7/viewing");
  await screen.findByText("選んだ物件の家 x=1");

  await clickLink(/一覧へ戻る/);
  await screen.findByRole("heading", { name: "物件一覧" });
});

test("見られない物件なら、すぐに理由を出し、一覧に戻れる", async () => {
  answers["/api/properties/7/viewing"] = () =>
    Response.json({ detail: "この物件は見られません" }, { status: 404 });
  open("/properties/7/viewing");

  expect((await screen.findByRole("alert")).textContent).toBe(
    "この物件は見られません",
  );
  await clickLink(/一覧へ戻る/);
  await screen.findByText("見本県見本市 1-2-3");
});

test("掲載中の物件が無ければ、そう知らせる", async () => {
  answers["/api/properties"] = () => Response.json([]);
  open("/");

  await screen.findByText("掲載中の物件はまだありません");
});

test("チャットで選んだ物が見える所へ移り、移れなければ知らせる", async () => {
  open("/properties/7/viewing");
  await screen.findByText("選んだ物件の家 x=1");

  await userEvent.click(screen.getByRole("button", { name: /チャット/ }));
  await screen.findByRole("alert");

  answers["/api/objects/12"] = answerObject;
  answers["/api/objects/12/splats"] = () => Response.json([0, 3]);
  await userEvent.click(screen.getByRole("button", { name: /チャット/ }));
  await screen.findByText("選んだ物件の家 x=5 光る粒=0,3");
  expect(screen.queryByRole("alert")).toBeNull();
});

test("壁紙・家具を選ぶと視点が止まってパネルが開き、もう一度押すと歩ける", async () => {
  open("/properties/7/viewing");
  const tool = await screen.findByRole("button", {
    name: "壁紙・家具・カメラ",
  });
  await screen.findByText("選んだ物件の家 x=1");

  await userEvent.click(tool);
  expect(screen.getByText("止まっている")).toBeTruthy();
  expect(screen.getByText("画像を作るパネル")).toBeTruthy();

  await userEvent.click(tool);
  expect(screen.queryByText("止まっている")).toBeNull();
  expect(screen.queryByText("画像を作るパネル")).toBeNull();
});

test("メモに残せなかった画像があれば、歩く状態に戻る前に確認する", async () => {
  const confirm = vi.spyOn(window, "confirm").mockReturnValue(false);
  open("/properties/7/viewing");
  const tool = await screen.findByRole("button", {
    name: "壁紙・家具・カメラ",
  });
  await userEvent.click(tool);
  await userEvent.click(await screen.findByText("画像を作るパネル"));

  await userEvent.click(tool);
  expect(confirm).toHaveBeenCalledWith("残せていない分は消えます。");
  expect(screen.getByText("画像を作るパネル")).toBeTruthy();

  confirm.mockReturnValue(true);
  await userEvent.click(tool);
  expect(screen.queryByText("画像を作るパネル")).toBeNull();
});

test("壁紙・家具を開いていても、チャットで選んだ物の所へ移ると、閉じて歩ける", async () => {
  answers["/api/objects/12"] = answerObject;
  answers["/api/objects/12/splats"] = () => Response.json([0, 3]);
  const confirm = vi.spyOn(window, "confirm");
  open("/properties/7/viewing");
  await userEvent.click(
    await screen.findByRole("button", { name: "壁紙・家具・カメラ" }),
  );
  await screen.findByText("止まっている");

  await userEvent.click(screen.getByRole("button", { name: "チャット 7" }));
  await screen.findByText("選んだ物件の家 x=5 光る粒=0,3");
  expect(screen.queryByText("止まっている")).toBeNull();
  expect(screen.queryByText("画像を作るパネル")).toBeNull();
  expect(confirm).not.toHaveBeenCalled();
});

test("メモに残せなかった画像があれば、物の所へ移る前に確認し、キャンセルなら移らない", async () => {
  const findObject = vi.fn(answerObject);
  answers["/api/objects/12"] = findObject;
  answers["/api/objects/12/splats"] = () => Response.json([0, 3]);
  const confirm = vi.spyOn(window, "confirm").mockReturnValue(false);
  open("/properties/7/viewing");
  await userEvent.click(
    await screen.findByRole("button", { name: "壁紙・家具・カメラ" }),
  );
  await userEvent.click(await screen.findByText("画像を作るパネル"));
  const chat = screen.getByRole("button", { name: "チャット 7" });

  await userEvent.click(chat);
  expect(confirm).toHaveBeenCalledWith("残せていない分は消えます。");
  expect(screen.getByText("止まっている")).toBeTruthy();
  expect(screen.getByText("画像を作るパネル")).toBeTruthy();
  expect(findObject).not.toHaveBeenCalled();

  confirm.mockReturnValue(true);
  await userEvent.click(chat);
  await screen.findByText("選んだ物件の家 x=5 光る粒=0,3");
  expect(screen.queryByText("画像を作るパネル")).toBeNull();
});

test("物を指すリンクで開くと、その物が見える所から始まり、物が光る", async () => {
  answers["/api/objects/12"] = answerObject;
  answers["/api/objects/12/splats"] = () => Response.json([0, 3]);
  open("/properties/7/viewing?object=12");

  await screen.findByText("選んだ物件の家 x=5 光る粒=0,3");
});

test("視点を指すリンクで開くと、その視点から始まる", async () => {
  open("/properties/7/viewing?viewpoint=3,1.5,2,0,0");

  await screen.findByText(/選んだ物件の家 x=3/);
});

test.each([
  ["低を選んでいれば 30 万", async () => "low", "300000 粒まで"],
  ["高を選んでいれば 300 万", async () => "high", "3000000 粒まで"],
  ["選んでいなければ 100 万", async () => undefined, "1000000 粒まで"],
  [
    "読めなければ 100 万",
    async () => {
      throw new Error("つながらない");
    },
    "1000000 粒まで",
  ],
])("家を描く粒の数の上限は、%s", async (_name, read, shown) => {
  readViewingQuality.mockImplementation(read);
  open("/properties/7/viewing");

  expect(await screen.findByText(shown)).toBeTruthy();
});

async function chooseLowInMenu() {
  open("/properties/7/viewing");
  const press = async (name: string) =>
    userEvent.click(await screen.findByRole("button", { name }));
  await press("メニューを開く");
  await press("低");
}

test("内見のメニューで品質を選ぶと、その場で粒の数を変え、アカウントに保存する", async () => {
  await chooseLowInMenu();

  expect(await screen.findByText("300000 粒まで")).toBeTruthy();
  expect(writeViewingQuality.mock.calls[0][0]).toBe("low");
  expect(screen.queryByRole("alert")).toBeNull();
});

test("品質を保存できなければ、知らせて、その内見では選んだ品質で描く", async () => {
  writeViewingQuality.mockRejectedValue(new Error("つながらない"));
  await chooseLowInMenu();

  expect((await screen.findByRole("alert")).textContent).toContain(
    "保存できませんでした",
  );
  expect(screen.getByText("300000 粒まで")).toBeTruthy();
});

test("内見のメニューで視点の感度を変えると、すぐに効き、開き直しても残る", async () => {
  open("/properties/7/viewing");
  expect(await screen.findByText("感度 1")).toBeTruthy();
  await userEvent.click(screen.getByRole("button", { name: "メニューを開く" }));
  fireEvent.change(screen.getByRole("slider", { name: /視点の感度/ }), {
    target: { value: "2.5" },
  });
  expect(screen.getByText("感度 2.5")).toBeTruthy();

  cleanup();
  open("/properties/7/viewing");
  expect(await screen.findByText("感度 2.5")).toBeTruthy();
});

async function openMemoList() {
  await userEvent.click(
    await screen.findByRole("button", { name: "メモ一覧" }),
  );
}

test("内見のメモ一覧で、今いる家のメモを押すと、道具と一覧を閉じて、書いた視点へ移る", async () => {
  answers["/api/memos"] = () => Response.json([memoAt(7, "棚", 9)]);
  open("/properties/7/viewing");
  await screen.findByText("選んだ物件の家 x=1");
  await userEvent.click(
    screen.getByRole("button", { name: "壁紙・家具・カメラ" }),
  );

  await openMemoList();
  await clickLink(/棚のメモ/);

  // 一覧から移るときは、光らせる粒が無い
  await screen.findByText(/選んだ物件の家 x=9/);
  expect(screen.queryByRole("dialog")).toBeNull();
  expect(screen.queryByText("止まっている")).toBeNull();
});

test("内見のメモ一覧で、ほかの家のメモを押すと、その物件の内見に移る", async () => {
  answers["/api/memos"] = () => Response.json([memoAt(8, "窓", 4)]);
  answers["/api/properties/8/viewing"] = () => Response.json(VIEWING);
  answers["/api/properties/8/splat-location"] = () =>
    Response.json({ url: null });
  answers["/api/properties/8/splat"] = () => new Response("ほかの家");
  open("/properties/7/viewing");

  await openMemoList();
  await clickLink(/窓のメモ/);

  await screen.findByText("ほかの家 x=4");
  expect(screen.queryByRole("dialog")).toBeNull();
});

test("メモ一覧を開いている間は視点を止め、閉じると歩ける", async () => {
  answers["/api/memos"] = () => Response.json([]);
  open("/properties/7/viewing");
  await screen.findByText("選んだ物件の家 x=1");

  await openMemoList();
  await screen.findByText("メモはまだありません");
  expect(screen.getByText("止まっている")).toBeTruthy();

  await userEvent.click(screen.getByRole("button", { name: "閉じる" }));
  expect(screen.queryByRole("dialog")).toBeNull();
  expect(screen.queryByText("止まっている")).toBeNull();
});

test("メモ一覧は、外の暗い所を押すと閉じ、中を押しても閉じない", async () => {
  answers["/api/memos"] = () => Response.json([]);
  open("/properties/7/viewing");
  await openMemoList();
  const empty = await screen.findByText("メモはまだありません");
  const dialog = screen.getByRole("dialog");

  await userEvent.click(empty);
  // 中で押してから外で離すと、click は dialog に届く
  fireEvent.pointerDown(empty);
  fireEvent.click(dialog);
  expect(screen.getByRole("dialog")).toBe(dialog);

  await userEvent.click(dialog);
  expect(screen.queryByRole("dialog")).toBeNull();
});

test("メモに残せなかった画像があれば、一覧のメモへ移る前に確認し、キャンセルなら移らない", async () => {
  answers["/api/memos"] = () => Response.json([memoAt(7, "棚", 9)]);
  const confirm = vi.spyOn(window, "confirm").mockReturnValue(false);
  open("/properties/7/viewing");
  await userEvent.click(
    await screen.findByRole("button", { name: "壁紙・家具・カメラ" }),
  );
  await userEvent.click(await screen.findByText("画像を作るパネル"));

  await openMemoList();
  await clickLink(/棚のメモ/);

  expect(confirm).toHaveBeenCalledWith("残せていない分は消えます。");
  expect(screen.getByRole("dialog")).toBeTruthy();
  expect(screen.getByText("画像を作るパネル")).toBeTruthy();
  expect(screen.queryByText(/選んだ物件の家 x=9/)).toBeNull();
});
