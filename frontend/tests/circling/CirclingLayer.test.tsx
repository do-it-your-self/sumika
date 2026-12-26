// @vitest-environment jsdom
import { QueryClientProvider } from "@tanstack/react-query";
import {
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
import type { ChatQuestion, ObjectSummary } from "../../src/api";
import { client } from "../../src/api/client.gen";
import { CirclingLayer } from "../../src/circling/CirclingLayer";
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

beforeEach(() => {
  house = { viewpoint: START, canvas: { height: 1080 } };
  sent = [];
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
});
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

function House() {
  const circling = useCircling();
  const [scene] = useState(
    () =>
      Object.assign(house, {
        locate: ([x, y]: number[]) => ({ at: [x, -y], distance: 2 }),
        findSurface: () => [0, 0, 0],
        capture: () => document.createElement("canvas"),
      }) as unknown as SplatScene,
  );
  return (
    <>
      <button type="button" onClick={circling.start}>
        囲んで聞く
      </button>
      {circling.isActive && (
        <CirclingLayer scanKey="sample" scene={scene} circling={circling} />
      )}
      <HouseChat
        propertyId={7}
        viewpointRef={{ current: ELSEWHERE }}
        circling={circling}
        isHouseHeld={circling.isActive}
        onVisitObject={() => {}}
      />
    </>
  );
}

const click = (name: string) =>
  fireEvent.click(screen.getByRole("button", { name }));

/** 画面は、幅が 200、高さが 100。 */
function draw(from: [number, number], to: [number, number]) {
  const paper = screen.getByRole("img", { name: "聞きたい物を囲む所" });
  const pointer = { pointerId: 1 };
  fireEvent.pointerDown(paper, {
    ...pointer,
    clientX: from[0],
    clientY: from[1],
  });
  fireEvent.pointerMove(paper, { ...pointer, clientX: to[0], clientY: to[1] });
  fireEvent.lostPointerCapture(paper, pointer);
}

function ask(question: string) {
  const input = screen.getByRole("textbox");
  fireEvent.change(input, { target: { value: question } });
  click("送信");
}

/** 次の質問に付ける囲みの名前。質問済みのものは含まない。 */
function attached() {
  return screen
    .queryAllByRole("button", { name: /を外す$/ })
    .map((button) => button.getAttribute("aria-label"));
}

async function circleShelf() {
  click("囲んで聞く");
  // 物の一覧が届くまでは、名前が分からない
  await waitFor(() => {
    draw([75, 25], [125, 75]);
    if (attached()[0] !== "棚を外す") click("囲んだ所を外す");
    expect(attached()).toEqual(["棚を外す"]);
  });
}

test("囲んだ所を、外すまで、質問に付けて送る", async () => {
  await circleShelf();
  draw([10, 10], [20, 20]);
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
  click("囲み終える");
  expect(attached()).toContain("棚を外す");

  house.viewpoint = ELSEWHERE;
  click("囲んで聞く");
  draw([10, 10], [20, 20]);

  expect(attached()).toEqual(["囲んだ所を外す"]);
});

test("札の ✕ を押すと、その囲みだけを消す", async () => {
  await circleShelf();
  draw([10, 10], [20, 20]);

  click("棚の囲みを消す");

  expect(attached()).toEqual(["囲んだ所を外す"]);
  expect(screen.queryByRole("button", { name: "棚の囲みを消す" })).toBeNull();
});

test("触れただけの点は、囲みにしない", () => {
  click("囲んで聞く");
  draw([50, 50], [50, 50]);

  expect(attached()).toEqual([]);
});

test("チャットをたたんでいても、囲み終えると開き、続けて質問できる", async () => {
  click("チャットをたたむ");
  click("囲んで聞く");
  draw([75, 25], [125, 75]);
  click("囲み終える");

  expect(attached()).toHaveLength(1);
  expect(screen.getByRole("textbox")).toBeTruthy();
});
