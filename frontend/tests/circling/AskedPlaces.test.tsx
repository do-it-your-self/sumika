// @vitest-environment jsdom
import { QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, test } from "vitest";
import type { ConversationDetail, QuestionMessage } from "../../src/api";
import { client } from "../../src/api/client.gen";
import { AskedPlaces } from "../../src/circling/AskedPlaces";
import {
  linkToQuestion,
  usePlacesInLink,
} from "../../src/circling/question-in-link";
import type { SplatScene } from "../../src/house-viewer/splat-scene";
import { createQueryClient } from "../../src/query-client";
import { viewpointInLink } from "../../src/viewing/viewpoint-in-link";

const VIEWPOINT = { x: 1, y: 1.5, z: -2, yaw: 0.5, pitch: 0 };
const LINE: [number, number][] = [
  [-0.1, 0],
  [0.1, 0.2],
];
const QUESTION: QuestionMessage = {
  id: 5,
  role: "user",
  body: "これは何？",
  viewpoint: VIEWPOINT,
  circled: [
    { line: LINE, object: { object_id: 8, name: "窓 3" } },
    { line: LINE, object: null },
  ],
};
const CONVERSATION: ConversationDetail = {
  id: 3,
  property_id: 7,
  property_name: "見本レジデンス 101",
  started_at: "2026-01-01T00:00:00Z",
  messages: [{ ...QUESTION, id: 4, circled: null }, QUESTION],
};

let house: { viewpoint: typeof VIEWPOINT };
let draw: () => void;

beforeEach(() => {
  house = { viewpoint: { ...VIEWPOINT } };
  client.setConfig({
    baseUrl: "http://localhost",
    fetch: async () => Response.json(CONVERSATION),
  });
});
afterEach(cleanup);

const scene = () =>
  Object.assign(house, {
    onDraw: (listener: () => void) => {
      draw = listener;
      listener();
      return () => {};
    },
  }) as unknown as SplatScene;

function Linked({ query, scene }: { query: string; scene: SplatScene }) {
  const params = new URLSearchParams(query);
  const places = usePlacesInLink(params);
  const viewpoint = viewpointInLink(params);
  if (!places || !viewpoint) return <p>囲みは無い</p>;
  return <AskedPlaces scene={scene} viewpoint={VIEWPOINT} places={places} />;
}

function open(question: QuestionMessage) {
  const link = linkToQuestion(7, 3, VIEWPOINT, question);
  render(
    <QueryClientProvider client={createQueryClient()}>
      <Linked
        query={new URL(link, "http://localhost").search}
        scene={scene()}
      />
    </QueryClientProvider>,
  );
}

const circles = () => screen.queryByRole("img", { name: "質問したときの囲み" });

test("質問のリンクで開くと、歩き出すまで、囲みと名前が出る", async () => {
  open(QUESTION);

  await screen.findByText("窓 3");
  expect(screen.getByText("囲んだ所")).toBeTruthy();
  expect(circles()).not.toBeNull();

  house.viewpoint = { ...VIEWPOINT, yaw: 0.6 };
  act(() => draw());
  expect(circles()).toBeNull();
  expect(screen.queryByText("窓 3")).toBeNull();
});

test("囲まずに聞いた質問のリンクでは、囲みは出ない", async () => {
  open({ ...QUESTION, id: 4, circled: null });

  await screen.findByText("囲みは無い");
  expect(circles()).toBeNull();
});
