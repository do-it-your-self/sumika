// @vitest-environment jsdom
import { QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, expect, test } from "vitest";
import { client } from "../api/client.gen";
import { createQueryClient } from "../query-client";
import { CompanyPage } from "./CompanyPage";

afterEach(cleanup);

test("会社の管理画面から、家の中を歩く画面を開ける", async () => {
  client.setConfig({
    baseUrl: "http://localhost",
    fetch: async () => Response.json([]),
  });
  render(
    <QueryClientProvider client={createQueryClient()}>
      <MemoryRouter initialEntries={["/company"]}>
        <Routes>
          <Route path="/company" element={<CompanyPage />} />
          <Route path="/viewing" element={<p>家の中</p>} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );

  await userEvent.click(screen.getByRole("link", { name: "家の中を歩く" }));

  expect(screen.getByText("家の中")).toBeTruthy();
});
