import { defaultKeymap, history, historyKeymap } from "@codemirror/commands";
import { markdownKeymap, markdownLanguage } from "@codemirror/lang-markdown";
import { EditorView, keymap } from "@codemirror/view";
import { useEffect, useRef } from "react";
import { livePreview } from "./live-preview";

/** 罫線の 1 行に、文字の 1 行が乗る形。見出しも、行の高さは変えない */
const PAPER_THEME = EditorView.theme({
  "&": { fontSize: "1rem" },
  "&.cm-focused": { outline: "none" },
  ".cm-scroller": { fontFamily: "inherit", lineHeight: "1.75rem" },
  ".cm-content": { padding: "0", caretColor: "var(--color-foreground)" },
  ".cm-line": { padding: "0 1rem" },
  ".cm-heading": { fontWeight: "700", fontSize: "1.125rem" },
  ".cm-strong": { fontWeight: "700" },
  ".cm-task": {
    accentColor: "var(--color-accent)",
    marginRight: "0.375rem",
    verticalAlign: "middle",
  },
});

interface MarkdownEditorProps {
  /** 何を打つ欄か */
  label: string;
  /** 開いたときに入っている文。後から替えても、欄は変わらない */
  initialText: string;
  onChange: (text: string) => void;
}

/** 打ちながら整う Markdown の欄。開いたら、すぐに打ち始められる。 */
export default function MarkdownEditor({
  label,
  initialText,
  onChange,
}: MarkdownEditorProps) {
  const placeRef = useRef<HTMLDivElement>(null);
  const viewRef = useRef<EditorView>(null);
  // エディタは作り直さないので、最新の受け取り先を覚えておく
  const onChangeRef = useRef(onChange);
  onChangeRef.current = onChange;
  const initialTextRef = useRef(initialText);

  useEffect(() => {
    const view = new EditorView({
      parent: placeRef.current ?? undefined,
      doc: initialTextRef.current,
      // 続きから打てるように、文の終わりから始める
      selection: { anchor: initialTextRef.current.length },
      extensions: [
        history(),
        // 箇条書きの行で Enter を押すと、次の行にも記号が付く
        keymap.of([...markdownKeymap, ...defaultKeymap, ...historyKeymap]),
        markdownLanguage,
        EditorView.lineWrapping,
        livePreview,
        PAPER_THEME,
        EditorView.contentAttributes.of({ "aria-label": label }),
        EditorView.updateListener.of(({ docChanged, state }) => {
          if (docChanged) onChangeRef.current(state.doc.toString());
        }),
      ],
    });
    viewRef.current = view;
    view.focus();
    return () => view.destroy();
  }, [label]);

  return (
    // 紙の余白を押したときの補助。打つ欄は、この中にある
    <div
      ref={placeRef}
      onPointerDown={(event) => {
        const view = viewRef.current;
        if (!view || event.target !== event.currentTarget) return;
        // 文より下の余白を押したら、文の終わりから打つ
        event.preventDefault();
        view.dispatch({ selection: { anchor: view.state.doc.length } });
        view.focus();
      }}
    />
  );
}
