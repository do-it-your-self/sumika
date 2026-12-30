/** メモのノートの、置き場所と見せ方。内見の画面が決める */
export interface NotePanel {
  /** ノートを置く所 */
  place: HTMLElement | null;
  /** 右の列ではなく、付箋のある所に浮いたダイアログにする。残したメモを開くときに使う */
  isFloating?: boolean;
  /** 見出しだけにして、下のチャットに場所を譲る */
  isCollapsed: boolean;
  /** 左上の「戻る」の右まで、横に広げる */
  isWide: boolean;
  onExpand: () => void;
  onToggleWide: () => void;
}
