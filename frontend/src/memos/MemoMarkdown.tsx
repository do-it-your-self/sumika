import { Square, SquareCheck } from "lucide-react";

/**
 * ノートに書いた Markdown を、見出し、箇条書き、チェック、太字の形で出す。
 * 札のボタンや、一覧のリンクの中にも置けるように、span だけで作る。
 */
export function MemoMarkdown({ text }: { text: string }) {
  return (
    <span className="block text-left">
      {text.split("\n").map((line, index) => (
        // biome-ignore lint/suspicious/noArrayIndexKey: 行は並び替わらず、中に状態を持たない
        <Line key={index} line={line} />
      ))}
    </span>
  );
}

function Line({ line }: { line: string }) {
  const heading = line.match(/^#{1,6}\s+(.*)$/);
  if (heading) {
    return (
      <span className="block font-bold text-base">
        <Words text={heading[1]} />
      </span>
    );
  }
  const check = line.match(/^\s*[-*]\s+\[([ xX])\]\s+(.*)$/);
  if (check) {
    let Icon = Square;
    let state = "まだ";
    if (check[1] !== " ") {
      Icon = SquareCheck;
      state = "済み";
    }
    return (
      <span className="flex items-start gap-1.5">
        <Icon
          aria-label={state}
          role="img"
          className="mt-0.5 size-4 shrink-0"
        />
        <span>
          <Words text={check[2]} />
        </span>
      </span>
    );
  }
  const item = line.match(/^\s*([-*]|\d+\.)\s+(.*)$/);
  if (item) {
    let mark = item[1];
    if (mark === "-" || mark === "*") mark = "•";
    return (
      <span className="flex gap-1.5">
        <span aria-hidden="true">{mark}</span>
        <span>
          <Words text={item[2]} />
        </span>
      </span>
    );
  }
  return (
    <span className="block min-h-[1lh]">
      <Words text={line} />
    </span>
  );
}

/** ** で挟んだ言葉を太字にする。 */
function Words({ text }: { text: string }) {
  return text.split(/\*\*(.+?)\*\*/).map((part, index) => {
    // 区切りの順に、ふつうの文と太字が交互に並ぶ
    if (index % 2 === 0) return part;
    // biome-ignore lint/suspicious/noArrayIndexKey: 言葉は並び替わらず、中に状態を持たない
    return <strong key={index}>{part}</strong>;
  });
}
