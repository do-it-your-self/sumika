import { QueryClientProvider } from "@tanstack/react-query";
import { renderToString } from "react-dom/server";
import { expect, test } from "vitest";
import { HomePage } from "../../src/pages/HomePage";
import { createQueryClient } from "../../src/query-client";

test("API の返事が来るまでは「確認中」と出す", () => {
  const html = renderToString(
    <QueryClientProvider client={createQueryClient()}>
      <HomePage />
    </QueryClientProvider>,
  );

  expect(html).toContain("確認中");
});
