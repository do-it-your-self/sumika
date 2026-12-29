// @vitest-environment jsdom
import { QueryClientProvider } from "@tanstack/react-query";
import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import { useState } from "react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import type { ChatQuestion, CircledPlace, ObjectSummary } from "../../src/api";
import { client } from "../../src/api/client.gen";
import { CirclingLayer } from "../../src/circling/CirclingLayer";
import { PlaceDragging } from "../../src/circling/PlaceDragging";
import { useCircling } from "../../src/circling/use-circling";
import { HouseChat } from "../../src/house-chat/HouseChat";
import type { SplatScene } from "../../src/house-viewer/splat-scene";
import { createQueryClient } from "../../src/query-client";

const START = { x: 1, y: 1.5, z: 2, yaw: 0, pitch: 0 };
const ELSEWHERE = { ...START, x: 4 };
// 画面の真ん中に、高さの半分の大きさで見える
const SHELF: ObjectSummary = {
  id: 3,
  entity_id: 3,
  local_id: 3,
  label: { label_id: 1, name: "shelf", ja: "棚", kind: "object" },
  splat_count: 1,
  box_min: [-0.25, -0.25, 0],
  box_max: [0.25, 0.25, 0],
  thumbnail_photo_id: null,
  opening: null,
};

let house: { viewpoint: typeof START; canvas: { height: number } };
let sent: ChatQuestion[];
const writeMemo = vi.fn<(place: CircledPlace) => void>();

beforeEach(() => {
  house = { viewpoint: START, canvas: { height: 1080 } };
  sent = [];
  writeMemo.mockClear();
  vi.stubGlobal("matchMedia", () => ({ matches: true }));
  // jsdom は、大きさも、指を追うことも、canvas も持たない
  vi.spyOn(Element.prototype, "getBoundingClientRect").mockReturnValue(
    new DOMRect(0, 0, 200, 100),
  );
  Element.prototype.setPointerCapture = () => {};
  vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
  vi.spyOn(HTMLCanvasElement.prototype, "toDataURL").mockReturnValue(
    "data:image/jpeg;base64,AAAA",
  );
  client.setConfig({
    baseUrl: "http://localhost",
    fetch: async (input) => {
      const request = input as Request;
      if (request.method === "GET") return Response.json([SHELF]);
      if (request.url.endsWith("/pointed-object")) {
        const { surface } = await request.json();
        if (surface[0] === 0) return Response.json(SHELF);
        return Response.json(null);
      }
      sent.push(await request.json());
      const end = { type: "answer_end", answer: "棚です。" };
      return new Response(`data: ${JSON.stringify(end)}\n\n`);
    },
  });
  render(
    <QueryClientProvider client={createQueryClient()}>
      <House />
    </QueryClientProvider>,
    { wrapper: MemoryRouter },
  );
  // チャットは、たたんだ状態で始まる
  click("チャット");
});
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

function House() {
  const circling = useCircling();
  const [buttonPlace, setButtonPlace] = useState<HTMLElement | null>(null);
  const [scene] = useState(
    () =>
      Object.assign(house, {
        locate: ([x, y]: number[]) => ({ at: [x, -y], distance: 2 }),
        // 棚は、画面の真ん中だけに見える
        findSurface: ([[x]]: number[][]) => ({
          point: [x, 0, 0],
          splats: [[7, 0.6]],
        }),
        capture: () => document.createElement("canvas"),
      }) as unknown as SplatScene,
  );
  return (
    <PlaceDragging onDrop={circling.quote}>
      <button type="button" onClick={circling.start}>
        ペン
      </button>
      {/* 画面では、ツールバーのペンをもう一度押すと呼ばれる */}
      <button type="button" onClick={circling.finish}>
        ペンをやめる
      </button>
      {circling.isActive && (
        <CirclingLayer
          scanKey="sample"
          scene={scene}
          circling={circling}
          onWriteMemo={writeMemo}
        />
      )}
      <HouseChat
        propertyId={7}
        viewpointRef={{ current: ELSEWHERE }}
        circling={circling}
        onVisitObject={() => {}}
        buttonPlace={buttonPlace}
        hasNote={false}
        isFront={false}
        onFrontChange={() => {}}
      />
      <div ref={setButtonPlace} />
    </PlaceDragging>
  );
}

const click = (name: string) =>
  fireEvent.click(screen.getByRole("button", { name }));

/** 画面は、幅が 200、高さが 100。 */
function drawLine(from: [number, number], to: [number, number]) {
  const paper = screen.getByRole("img", { name: "物を囲む所" });
  const pointer = { pointerId: 1 };
  fireEvent.pointerDown(paper, {
    ...pointer,
    clientX: from[0],
    clientY: from[1],
  });
  fireEvent.pointerMove(paper, { ...pointer, clientX: to[0], clientY: to[1] });
  fireEvent.lostPointerCapture(paper, pointer);
}

/** 線を引き、何を囲んだかの答えを待つ。 */
async function draw(from: [number, number], to: [number, number]) {
  drawLine(from, to);
  await act(() => new Promise((resolve) => setTimeout(resolve, 20)));
}

function ask(question: string) {
  const input = screen.getByRole("textbox");
  fireEvent.change(input, { target: { value: question } });
  click("送信");
}

/** 囲んだ所の名前。引用していないものも含む。 */
function circled() {
  return screen
    .queryAllByRole("button", { name: /の囲みを消す$/ })
    .map((button) => button.getAttribute("aria-label"));
}

/** 札を押して、質問に引用する。 */
function quote(name: string) {
  click(name);
  click("AI に質問");
}

/** 次の質問に付ける囲みの名前。質問済みのものは含まない。 */
function attached() {
  return screen
    .queryAllByRole("button", { name: /を外す$/ })
    .map((button) => button.getAttribute("aria-label"));
}

async function circleShelf() {
  click("ペン");
  await draw([75, 25], [125, 75]);
  expect(circled()).toEqual(["棚の囲みを消す"]);
}

test("引用した囲みを、外すまで、質問に付けて送る", async () => {
  await circleShelf();
  await draw([10, 10], [20, 20]);
  expect(attached()).toEqual([]);
  quote("棚");
  quote("囲んだ所");
  // もう一度選んでも、1 つしか付かない
  quote("棚");
  expect(attached()).toEqual(["棚を外す", "囲んだ所を外す"]);

  ask("これは何？");
  await waitFor(() => expect(sent).toHaveLength(1));

  const shelf = {
    line: [
      [-0.25, -0.25],
      [0.25, 0.25],
    ],
    object_id: 3,
  };
  const wall = {
    line: [
      [-0.9, -0.4],
      [-0.8, -0.3],
    ],
    object_id: null,
  };
  expect(sent[0]).toEqual({
    question: "これは何？",
    history: [],
    // 歩いたあとに聞いても、囲んだときの視点を送る
    viewpoint: START,
    screen: { circles: [shelf, wall], picture: "AAAA" },
  });
  const asked = within(screen.getByRole("log"));
  expect(asked.getByRole("list", { name: "囲んだ所" }).textContent).toBe(
    "棚囲んだ所",
  );

  click("囲んだ所を外す");
  ask("何色？");
  await waitFor(() => expect(sent).toHaveLength(2));
  expect(sent[1].screen?.circles).toEqual([shelf]);

  click("棚を外す");
  ask("窓の幅は？");
  await waitFor(() => expect(sent).toHaveLength(3));
  expect(sent[2].screen).toBeUndefined();
  expect(sent[2].viewpoint).toEqual(ELSEWHERE);
});

test("歩いてから囲み直すと、前の囲みは残らない", async () => {
  await circleShelf();
  quote("棚");
  click("ペンをやめる");

  house.viewpoint = ELSEWHERE;
  click("ペン");
  await draw([10, 10], [20, 20]);

  expect(circled()).toEqual(["囲んだ所の囲みを消す"]);
  // 引用は、別の視点の囲みを引用するまで残る
  expect(attached()).toEqual(["棚を外す"]);
  quote("囲んだ所");
  expect(attached()).toEqual(["囲んだ所を外す"]);
});

test("札の ✕ を押すと、その囲みだけを消す", async () => {
  await circleShelf();
  await draw([10, 10], [20, 20]);
  quote("棚");
  quote("囲んだ所");

  click("棚の囲みを消す");

  expect(attached()).toEqual(["囲んだ所を外す"]);
  expect(screen.queryByRole("button", { name: "棚の囲みを消す" })).toBeNull();
});

test("触れただけの点は、囲みにしない", async () => {
  click("ペン");
  await draw([50, 50], [50, 50]);

  expect(circled()).toEqual([]);
});

test("名前を待つ間に続けて囲んでも、どちらも残る", async () => {
  click("ペン");
  drawLine([75, 25], [125, 75]);
  await draw([10, 10], [20, 20]);

  expect(circled().sort()).toEqual(["囲んだ所の囲みを消す", "棚の囲みを消す"]);
});

test("チャットをたたんでいても、AI に質問を選ぶと開き、続けて書ける", async () => {
  click("チャットをたたむ");
  await circleShelf();
  quote("棚");

  expect(attached()).toEqual(["棚を外す"]);
  expect(document.activeElement).toBe(screen.getByRole("textbox"));
  expect(screen.queryByRole("button", { name: "AI に質問" })).toBeNull();
});

test("メモを残すを選ぶと、その囲みからメモを書き始める", async () => {
  await circleShelf();
  click("棚");
  click("メモを残す");
  expect(writeMemo.mock.calls[0][0].object?.name).toBe("棚");
});

test("ペンを使っている間は、囲むように案内する", () => {
  const guide = "メモを残したい場所をペンで囲んでください";
  expect(screen.queryByText(guide)).toBeNull();

  click("ペン");
  expect(screen.getByText(guide)).toBeTruthy();

  click("ペンをやめる");
  expect(screen.queryByText(guide)).toBeNull();
});

test("引用から外しても、囲みは残る", async () => {
  await circleShelf();
  quote("棚");
  click("棚を外す");

  expect(attached()).toEqual([]);
  expect(circled()).toEqual(["棚の囲みを消す"]);
});

/** 札をつかんで動かし、チャットの上で放す。どの要素も、左上から 200 × 100 にある。 */
async function dragTag(name: string, to: [number, number]) {
  const pointer = { pointerId: 1, isPrimary: true, button: 0 };
  const tag = screen.getByRole("button", { name });
  fireEvent.pointerDown(tag, { ...pointer, clientX: 10, clientY: 10 });
  fireEvent.pointerMove(document, { ...pointer, clientX: 30, clientY: 10 });
  await screen.findByText(`${name}をつかみました`);
  fireEvent.pointerMove(document, {
    ...pointer,
    clientX: to[0],
    clientY: to[1],
  });
  // 置く所を調べ終えるのを待つ
  await act(() => new Promise((resolve) => setTimeout(resolve, 50)));
  fireEvent.pointerUp(document, pointer);
}

test("札をチャットへ運ぶと、質問に引用する。外に置くと、何もしない", async () => {
  await circleShelf();

  await dragTag("棚", [500, 500]);
  expect(attached()).toEqual([]);

  await dragTag("棚", [50, 50]);
  await waitFor(() => expect(attached()).toEqual(["棚を外す"]));
});

test("チャットをたたんでいるときは、ツールバーのボタンへ運ぶと、開いて引用する", async () => {
  click("チャットをたたむ");
  await circleShelf();

  await dragTag("棚", [50, 50]);

  await waitFor(() => expect(attached()).toEqual(["棚を外す"]));
  expect(screen.getByRole("textbox")).toBeTruthy();
});
