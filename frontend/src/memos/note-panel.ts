/** 右の列に出すメモのノートの、置き場所と見せ方。内見の画面が決める */
export interface NotePanel {
  /** ノートを置く所 */
  place: HTMLElement | null;
  /** 見出しだけにして、下のチャットに場所を譲る */
  isCollapsed: boolean;
  /** 左上の「戻る」の右まで、横に広げる */
  isWide: boolean;
  onExpand: () => void;
  onToggleWide: () => void;
}
