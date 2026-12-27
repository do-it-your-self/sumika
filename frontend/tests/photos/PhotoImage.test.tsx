// @vitest-environment jsdom
import { QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, waitFor } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { client } from "../../src/api/client.gen";
import { PhotoImage } from "../../src/photos/PhotoImage";
import { createQueryClient } from "../../src/query-client";

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

test("ログインの情報を付けて受け取った写真を出し、使い終わったら捨てる", async () => {
  // jsdom には、この 2 つが無い
  URL.createObjectURL = vi.fn(() => "blob:photo");
  URL.revokeObjectURL = vi.fn();
  const answer = vi.fn(async (_request: Request) => {
    return new Response("photo", { headers: { "Content-Type": "image/jpeg" } });
  });
  client.setConfig({
    baseUrl: "http://localhost",
    auth: () => "access-token",
    fetch: (request) => answer(request as Request),
  });

  const { container, unmount } = render(
    <QueryClientProvider client={createQueryClient()}>
      <PhotoImage photoId={3} />
    </QueryClientProvider>,
  );

  const image = container.querySelector("img");
  await waitFor(() => expect(image?.getAttribute("src")).toBe("blob:photo"));
  const [request] = answer.mock.calls[0];
  expect(request.url).toBe("http://localhost/api/photos/3/image");
  expect(request.headers.get("Authorization")).toBe("Bearer access-token");

  unmount();
  expect(URL.revokeObjectURL).toHaveBeenCalledWith("blob:photo");
});
