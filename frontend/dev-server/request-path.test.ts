import { expect, test } from "vitest";
import { hasRelativePart } from "./request-path";

test.each([
  "/",
  "/src/main.tsx?t=1",
  "/@fs/D:/data/house%20a.spz",
  "/api/scans?next=/../",
])("ブラウザーが送るパスは通す：%s", (url) => {
  expect(hasRelativePart(url)).toBe(false);
});

test.each([
  "/src/../.env",
  "/src/%2e%2e/.env",
  "/src/..%2f.env",
  "/src/..\\.env",
  "/src/main.tsx/.",
])("ほかの場所を指せるパスは断る：%s", (url) => {
  expect(hasRelativePart(url)).toBe(true);
});
