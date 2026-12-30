// @vitest-environment jsdom
import { QueryClientProvider } from "@tanstack/react-query";
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { afterEach, beforeEach, expect, test } from "vitest";
import type { MemoSummary } from "../../src/api";
import { client } from "../../src/api/client.gen";
import { PropertyMemosPage } from "../../src/pages/PropertyMemosPage";
import { createQueryClient } from "../../src/query-client";

const SCENE = {
  object: {
    id: 3,
    label: { label_id: 1, name: "shelf", ja: "棚", kind: "object" },
  },
  text: "## 窓\n- 網戸を確かめる",
  note_strokes: [],
  has_edited_picture: false,
  images: [],
  viewpoint: { x: 1, y: 1.5, z: -2, yaw: 0.5, pitch: 0 },
};
const MEMO: MemoSummary = {
  id: 5,
  property_id: 7,
  property_name: "見本レジデンス 101",
  created_at: "2026-01-01T00:00:00Z",
  scene: SCENE,
};

let memos: MemoSummary[];
let requested: string[];

beforeEach(() => {
  requested = [];
  // jsdom には、この 2 つが無い
  URL.createObjectURL = () => "blob:memo";
  URL.revokeObjectURL = () => {};
  client.setConfig({
    baseUrl: "http://localhost",
    fetch: async (request) => {
      const { pathname } = new URL((request as Request).url);
      requested.push(pathname);
      if (pathname === "/api/memos") return Response.json(memos);
      return new Response("memo", {
        headers: { "Content-Type": "image/jpeg" },
      });
    },
  });
});

afterEach(cleanup);

/** 開いた内見が、どこへ戻るかを出す。 */
function Opened() {
  return <p>戻り先 {useLocation().state?.returnPath}</p>;
}

function openMemos() {
  return render(
    <QueryClientProvider client={createQueryClient()}>
      <MemoryRouter initialEntries={["/company/properties/7/memos"]}>
        <Routes>
          <Route
            path="/company/properties/:propertyId/memos"
            element={<PropertyMemosPage />}
          />
          <Route path="/properties/:propertyId/viewing" element={<Opened />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

test("サムネイルを押すと、書いたときの視点から内見を始める", async () => {
  memos = [MEMO];
  const { container } = openMemos();

  const card = await screen.findByRole("link", { name: /棚のメモ/ });
  expect(card.getAttribute("href")).toBe(
    "/properties/7/viewing?viewpoint=1,1.5,-2,0.5,0",
  );
  await waitFor(() =>
    expect(container.querySelector("img")?.getAttribute("src")).toBe(
      "blob:memo",
    ),
  );
  expect(requested).toContain("/api/memos/5/thumbnail");
  // ノートの文字は、記号を外した形で出る
  expect(card.textContent).toContain("網戸を確かめる");
  expect(card.textContent).not.toContain("##");
});

test("内見で見せる家が替わった後のメモは、サムネイルと、戻れない理由を出す", async () => {
  memos = [{ ...MEMO, scene: { ...SCENE, viewpoint: null } }];
  openMemos();

  await screen.findByText(
    "内見で見せる家が替わったため、書いた場所へは戻れません",
  );
  expect(requested).toContain("/api/memos/5/thumbnail");
  expect(screen.queryByRole("link", { name: /棚のメモ/ })).toBeNull();
});

test("画像を変えたメモは、作った画像と元の画像を切り替えて見られる", async () => {
  memos = [{ ...MEMO, scene: { ...SCENE, has_edited_picture: true } }];
  openMemos();

  const card = await screen.findByRole("link", { name: /棚のメモ/ });
  expect(card.getAttribute("href")).toContain("/properties/7/viewing");
  await waitFor(() =>
    expect(requested).toContain("/api/memos/5/pictures/edited"),
  );
  fireEvent.click(screen.getByRole("button", { name: "元の画像" }));
  await waitFor(() =>
    expect(requested).toContain("/api/memos/5/pictures/original"),
  );
  expect(requested).not.toContain("/api/memos/5/thumbnail");
});

test("掲載が終わった物件のメモは、名前と日時だけを出し、開けない", async () => {
  memos = [{ ...MEMO, scene: null }];
  openMemos();

  expect(
    await screen.findByText("物件の掲載が終わったため、見られません"),
  ).toBeTruthy();
  expect(screen.getByText(/^2026\/01\/01/)).toBeTruthy();
  expect(requested).not.toContain("/api/memos/5/thumbnail");
  expect(screen.queryAllByRole("link", { name: /2026/ })).toEqual([]);
});

test("メモがまだ無ければ、そう知らせる", async () => {
  memos = [];
  openMemos();

  await screen.findByText("メモはまだありません");
});

test("ほかの物件のメモは出さない", async () => {
  memos = [{ ...MEMO, property_id: 8 }];
  openMemos();

  await screen.findByText("メモはまだありません");
});

test("メモから開いた内見は、物件の詳細のメモへ戻る", async () => {
  memos = [MEMO];
  openMemos();

  fireEvent.click(await screen.findByRole("link", { name: /棚のメモ/ }));

  await screen.findByText("戻り先 /company/properties/7/memos");
});
