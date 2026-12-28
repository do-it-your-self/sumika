// @vitest-environment jsdom
import { markdownLanguage } from "@codemirror/lang-markdown";
import { EditorView } from "@codemirror/view";
import { fireEvent } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";
import { livePreview } from "../../src/memos/live-preview";
import { stubTextMeasurement } from "./stub-text-measurement";

stubTextMeasurement();

let view: EditorView;
afterEach(() => view.destroy());

/** 打つ欄を選んでいない形。全部の行が整う。 */
function open(doc: string) {
  view = new EditorView({
    doc,
    parent: document.body,
    extensions: [markdownLanguage, livePreview],
  });
}

const lines = () =>
  [...view.contentDOM.querySelectorAll(".cm-line")].map(
    (line) => line.textContent,
  );

test("見出し、箇条書き、太字の記号を隠して整える", () => {
  open("## 玄関\n- 傘\n1. 鍵\n**左**に置く");

  expect(lines()).toEqual(["玄関", "• 傘", "1. 鍵", "左に置く"]);
  expect(view.contentDOM.querySelector(".cm-heading")?.textContent).toBe(
    "玄関",
  );
  expect(view.contentDOM.querySelector(".cm-strong")?.textContent).toContain(
    "左",
  );
});

test("チェックを押すと、文の中の印を書き換える", () => {
  open("- [ ] 手すりを聞く");
  const box = view.contentDOM.querySelector<HTMLInputElement>("input");

  fireEvent.click(box as HTMLInputElement);

  expect(view.state.doc.toString()).toBe("- [x] 手すりを聞く");
});
