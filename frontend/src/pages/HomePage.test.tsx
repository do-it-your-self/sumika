import { QueryClientProvider } from "@tanstack/react-query";
import { renderToString } from "react-dom/server";
import { expect, test } from "vitest";
import { createQueryClient } from "../query-client";
import { HomePage } from "./HomePage";

test("API の返事が来るまでは「確認中」と出す", () => {
  const html = renderToString(
    <QueryClientProvider client={createQueryClient()}>
      <HomePage />
    </QueryClientProvider>,
  );

  expect(html).toContain("確認中");
});
