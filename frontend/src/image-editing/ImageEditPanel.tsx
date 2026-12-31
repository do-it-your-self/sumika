import { Minus, Sofa } from "lucide-react";
import { type ReactNode, useState } from "react";
import { CollapsedHeader, PanelTitle } from "../viewing/panel-header";

/** 右の列に出すパネルの、置き場所と見せ方。内見の画面が決める */
export interface PanelPlace {
  /** パネルを置く所 */
  place: HTMLElement | null;
  /** 見出しだけにして、下のチャットに場所を譲る */
  isCollapsed: boolean;
  onExpand: () => void;
}

/**
 * 右の列に出すパネル。チャットと同じく、地図の下の残りの高さを使う。
 * 縦長の画面では、家が見えるように、下に寄せて低くする。
 * パネルの後ろも囲んだり見たりできるように、見出しだけにもできる。
 */
export function ImageEditPanel({
  panel: { isCollapsed, onExpand },
  children,
}: {
  panel: PanelPlace;
  children: ReactNode;
}) {
  const [isFolded, setIsFolded] = useState(false);
  const isHeaderOnly = isCollapsed || isFolded;
  // 見出しだけのときは、下のチャットに高さを譲る
  let height = "min-h-0 grow";
  if (isHeaderOnly) height = "min-h-14 grow-0";

  function expand() {
    setIsFolded(false);
    onExpand();
  }

  return (
    <section
      data-tool-panel
      aria-label="壁紙・家具の画像"
      className={`pointer-events-auto flex w-100 max-w-full basis-0 flex-col overflow-hidden rounded-2xl bg-panel text-sm shadow-md portrait:mt-auto portrait:max-h-[45dvh] ${height}`}
    >
      {isHeaderOnly && (
        <CollapsedHeader icon={Sofa} name="壁紙・家具" onExpand={expand} />
      )}
      {/* 見出しだけにしている間も、打った指示と、作りかけの画像を残す */}
      <div hidden={isHeaderOnly} className="flex min-h-0 flex-1 flex-col">
        <div className="flex items-center justify-between p-1.5">
          <PanelTitle icon={Sofa} name="壁紙・家具" />
          <button
            type="button"
            aria-label="壁紙・家具をたたむ"
            title="壁紙・家具をたたむ"
            onClick={() => setIsFolded(true)}
            className="grid size-11 place-content-center rounded-full hover:bg-foreground/10"
          >
            <Minus aria-hidden="true" className="size-5" />
          </button>
        </div>
        {/* 入力欄の台を、パネルの左右と下の端まで広げられるように、余白は中身が持つ */}
        <div className="flex min-h-0 flex-1 flex-col">{children}</div>
      </div>
    </section>
  );
}
