// @vitest-environment jsdom
import { QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeEach, expect, test } from "vitest";
import type { SecurityNotes } from "../../src/api";
import { client } from "../../src/api/client.gen";
import { SecurityNotesPage } from "../../src/pages/SecurityNotesPage";
import { createQueryClient } from "../../src/query-client";
import { usePlaceToReturn } from "../../src/viewing/place-to-return";

const NOTES = "/api/companies/me/properties/1/security-notes";
let notes: SecurityNotes;
/** 文を書いてもらったときの返事 */
let write: () => Response;
let received: string[];

function noteOf(severity: "high" | "low", object_id: number) {
  return {
    object_id,
    name: `窓 ${object_id}`,
    severity,
    evidence: [`${object_id} 番目の根拠`],
    text: null as string | null,
  };
}

beforeEach(() => {
  notes = {
    notes: [noteOf("high", 1), noteOf("low", 2)],
  };
  write = () =>
    Response.json({
      ...notes,
      notes: notes.notes.map((note) => ({ ...note, text: "書いた文" })),
    });
  received = [];
  client.setConfig({
    baseUrl: "http://localhost",
    fetch: async (input) => {
      const request = input as Request;
      const { pathname } = new URL(request.url);
      received.push(`${request.method} ${pathname}`);
      if (pathname === NOTES) return Response.json(notes);
      if (pathname === `${NOTES}/texts`) return write();
      return Response.json([{ id: 1, name: "見本レジデンス 101" }]);
    },
  });
});

afterEach(cleanup);

/** 内見の代わりに、左上のボタンの行き先だけを出す。 */
function ReturnTarget() {
  return <p>戻る先 {usePlaceToReturn().path}</p>;
}

function open() {
  render(
    <QueryClientProvider client={createQueryClient()}>
      <MemoryRouter initialEntries={["/company/properties/1/security"]}>
        <Routes>
          <Route
            path="/company/properties/:propertyId/security"
            element={<SecurityNotesPage />}
          />
          <Route
            path="/company/properties/:propertyId"
            element={<p>物件の画面</p>}
          />
          <Route
            path="/properties/:propertyId/viewing"
            element={<ReturnTarget />}
          />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

test("重さごとに並べ、窓やドアの見える所へ移れる", async () => {
  open();

  expect(await screen.findAllByText("書いた文")).toHaveLength(2);
  expect(
    screen
      .getAllByRole("heading", { level: 4 })
      .map((heading) => heading.textContent),
  ).toEqual(["重さ 高", "重さ 低"]);
  const targets = screen
    .getAllByRole("link")
    .map((link) => link.getAttribute("href"));
  expect(targets).toEqual([
    "/properties/1/viewing?object=1",
    "/properties/1/viewing?object=2",
  ]);
});

test("窓から内見を始めると、防犯の設定に戻れる", async () => {
  open();
  await userEvent.click(await screen.findByRole("link", { name: /窓 1/ }));

  await screen.findByText("戻る先 /company/properties/1/security");
});

test("指摘が 1 つも無ければ、画面を出さずに物件へ戻す", async () => {
  notes.notes = [];
  open();

  await screen.findByText("物件の画面");
  expect(received).not.toContain(`POST ${NOTES}/texts`);
});

test("文がそろっていれば、書いてもらわない", async () => {
  notes.notes = [{ ...noteOf("high", 1), text: "前に書いた文" }];
  open();

  expect(await screen.findByText("前に書いた文")).toBeTruthy();
  expect(received).not.toContain(`POST ${NOTES}/texts`);
});

test("文を書けなくても、重さと根拠を出す", async () => {
  write = () => Response.json({ detail: "作れません" }, { status: 502 });
  open();

  expect(await screen.findByRole("alert")).toBeTruthy();
  expect(screen.getByText("重さ 高")).toBeTruthy();
  expect(screen.getByText("1 番目の根拠")).toBeTruthy();
  expect(
    received.filter((request) => request === `POST ${NOTES}/texts`),
  ).toHaveLength(1);
});
