// @vitest-environment jsdom
import { QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, test } from "vitest";
import type { CircledPlace } from "../../src/api";
import { client } from "../../src/api/client.gen";
import type { LightPicture } from "../../src/circling/light-picture";
import { PlaceLight } from "../../src/circling/PlaceLight";
import type { SplatScene } from "../../src/house-viewer/splat-scene";
import { createQueryClient } from "../../src/query-client";

const LINE: CircledPlace["line"] = [
  [0, 0],
  [0.2, 0.1],
];
const SPLATS = [4, 5, 6];

let lit: string[];
let objectDelay: number;
let captured: number[][];

beforeEach(() => {
  lit = [];
  objectDelay = 0;
  captured = [];
  client.setConfig({
    baseUrl: "http://localhost",
    fetch: async () => Response.json(SPLATS),
  });
});
afterEach(cleanup);

function light(name: string) {
  lit.push(name);
  return () => {
    lit = lit.filter((one) => one !== name);
  };
}

function show(object: CircledPlace["object"]) {
  const picture = {
    lightInside: () => light("内側"),
    lightObject: (_: unknown, delay: number) => {
      objectDelay = delay;
      return light("物");
    },
  } as unknown as LightPicture;
  const scene = {
    captureShape: async (splats: number[]) => {
      captured.push(splats);
      return {};
    },
  } as unknown as SplatScene;
  return render(
    <QueryClientProvider client={createQueryClient()}>
      <PlaceLight
        scene={scene}
        picture={picture}
        place={{ line: LINE, object }}
      />
    </QueryClientProvider>,
  );
}

test("内側に続けて、囲んだ物を光らせ、囲みを外すと、どちらも消す", async () => {
  const { unmount } = show({ object_id: 3, name: "棚" });

  expect(lit).toEqual(["内側"]);
  await waitFor(() => expect(lit).toEqual(["内側", "物"]));
  expect(captured).toEqual([SPLATS]);
  expect(objectDelay).toBeGreaterThan(0);

  unmount();
  expect(lit).toEqual([]);
});

test("名前の付いた物が無ければ、内側だけを光らせる", async () => {
  show(null);

  await new Promise((resolve) => setTimeout(resolve, 20));
  expect(lit).toEqual(["内側"]);
  expect(captured).toEqual([]);
});
