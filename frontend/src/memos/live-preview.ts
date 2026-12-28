import { syntaxTree } from "@codemirror/language";
import type { Range } from "@codemirror/state";
import {
  Decoration,
  type DecorationSet,
  type EditorView,
  ViewPlugin,
  type ViewUpdate,
  WidgetType,
} from "@codemirror/view";

const HIDDEN = Decoration.replace({});
const HEADING = Decoration.line({ class: "cm-heading" });
const STRONG = Decoration.mark({ class: "cm-strong" });

/** 箇条書きの「- 」の代わりに出す点。 */
class Bullet extends WidgetType {
  toDOM() {
    const dot = document.createElement("span");
    dot.textContent = "•";
    return dot;
  }
}

/** 「- [ ]」の代わりに出すチェック。押すと、文の中の印を書き換える。 */
class Check extends WidgetType {
  constructor(private readonly isDone: boolean) {
    super();
  }

  eq(other: Check) {
    return other.isDone === this.isDone;
  }

  toDOM(view: EditorView) {
    const box = document.createElement("input");
    box.type = "checkbox";
    box.className = "cm-task";
    box.checked = this.isDone;
    box.setAttribute("aria-label", "済み");
    // 押しても、カーソルを動かさない
    box.addEventListener("mousedown", (event) => event.preventDefault());
    box.addEventListener("change", () => {
      if (view.state.readOnly) return;
      const line = view.state.doc.lineAt(view.posAtDOM(box));
      const from = line.from + line.text.indexOf("[");
      let mark = "[ ]";
      if (box.checked) mark = "[x]";
      view.dispatch({
        changes: { from, to: from + mark.length, insert: mark },
      });
    });
    return box;
  }

  ignoreEvent() {
    return true;
  }
}

/** カーソルのある行の番号。打ち直せるように、この行は記号のまま出す。 */
function editingLines(view: EditorView): Set<number> {
  const lines = new Set<number>();
  if (!view.hasFocus) return lines;
  const { doc, selection } = view.state;
  for (const { from, to } of selection.ranges) {
    const last = doc.lineAt(to).number;
    for (let line = doc.lineAt(from).number; line <= last; line++) {
      lines.add(line);
    }
  }
  return lines;
}

/** 見出し、太字、箇条書き、チェックを整える飾りを作る。札や一覧の表示と同じ書き方だけを扱う。 */
function decorate(view: EditorView): DecorationSet {
  const { doc } = view.state;
  const editing = editingLines(view);
  const marks: Range<Decoration>[] = [];

  syntaxTree(view.state).iterate({
    enter({ name, from, to, node }) {
      if (name.startsWith("ATXHeading")) {
        marks.push(HEADING.range(doc.lineAt(from).from));
      }
      if (name === "StrongEmphasis") marks.push(STRONG.range(from, to));
      if (editing.has(doc.lineAt(from).number)) return;

      const parent = node.parent?.name ?? "";
      if (name === "HeaderMark" && parent.startsWith("ATX")) {
        // 記号の後の空白も隠す
        let end = to;
        if (doc.sliceString(end, end + 1) === " ") end += 1;
        marks.push(HIDDEN.range(from, end));
      }
      if (name === "EmphasisMark" && parent === "StrongEmphasis") {
        marks.push(HIDDEN.range(from, to));
      }
      if (name === "ListMark") {
        const marker = node.nextSibling?.getChild("TaskMarker");
        if (marker) {
          const isDone = doc.sliceString(marker.from, marker.to) !== "[ ]";
          const check = Decoration.replace({ widget: new Check(isDone) });
          marks.push(check.range(from, marker.to));
          return;
        }
        // 番号の箇条書きは、番号のまま出す
        if (["-", "*", "+"].includes(doc.sliceString(from, to))) {
          const bullet = Decoration.replace({ widget: new Bullet() });
          marks.push(bullet.range(from, to));
        }
      }
    },
  });
  return Decoration.set(marks, true);
}

/** Obsidian のように、打ちながら Markdown を整える。カーソルの無い行は、記号を隠す。 */
export const livePreview = ViewPlugin.fromClass(
  class {
    decorations: DecorationSet;

    constructor(view: EditorView) {
      this.decorations = decorate(view);
    }

    update(update: ViewUpdate) {
      const isParsed =
        syntaxTree(update.startState) !== syntaxTree(update.state);
      if (
        update.docChanged ||
        update.selectionSet ||
        update.focusChanged ||
        isParsed
      ) {
        this.decorations = decorate(update.view);
      }
    }
  },
  { decorations: (plugin) => plugin.decorations },
);
