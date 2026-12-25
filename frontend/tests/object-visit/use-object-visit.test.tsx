// @vitest-environment jsdom
import { QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, renderHook, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, expect, test } from "vitest";
import { client } from "../../src/api/client.gen";
import { useObjectVisit } from "../../src/object-visit/use-object-visit";
import { createQueryClient } from "../../src/query-client";

const ROOM = { x: 9, y: 1.5, z: 0, yaw: 0, pitch: 0 };

afterEach(cleanup);

/** 物の場所を聞かれたら、`answerObject` を呼ぶまで答えない。 */
function openVisit() {
  let answerObject = () => {};
  const answered = new Promise<void>((resolve) => {
    answerObject = resolve;
  });
  client.setConfig({
    baseUrl: "http://localhost",
    fetch: async (input) => {
      const { pathname } = new URL((input as Request).url);
      await answered;
      if (pathname.endsWith("/splats")) return Response.json([0, 3]);
      return Response.json({
        box_min: [0, 0, 0],
        box_max: [1, 1, 1],
        thumbnail: { viewer_camera: { position: [5, 1, 0] } },
      });
    },
  });
  const queryClient = createQueryClient();
  const { result } = renderHook(useObjectVisit, {
    wrapper: ({ children }: { children: ReactNode }) => (
      <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
    ),
  });
  return { result, answerObject };
}

test("物のあとに部屋を選んだら、物の場所があとから分かっても、部屋にいる", async () => {
  const { result, answerObject } = openVisit();
  act(() => result.current.visit(12));
  act(() => result.current.goTo(ROOM));
  await act(async () => {
    answerObject();
    await new Promise((resolve) => setTimeout(resolve, 50));
  });

  expect(result.current.destination).toEqual({ viewpoint: ROOM, splats: [] });
});

test("部屋のあとに物を選んだら、物の所へ行く", async () => {
  const { result, answerObject } = openVisit();
  act(() => result.current.goTo(ROOM));
  act(() => result.current.visit(12));
  answerObject();

  await waitFor(() =>
    expect(result.current.destination?.splats).toEqual([0, 3]),
  );
});
