import { MemoDialog } from "./MemoDialog";
import type { ShowPlace } from "./MemoList";
import { OwnMemoList } from "./OwnMemoList";

interface MemoListDialogProps {
  onClose: () => void;
  onShowPlace: ShowPlace;
}

/** 内見を離れずに、残したメモを見返すダイアログ。すべての物件のメモを出す。 */
export function MemoListDialog({ onClose, onShowPlace }: MemoListDialogProps) {
  return (
    <MemoDialog title="メモ一覧" onClose={onClose}>
      <OwnMemoList onShowPlace={onShowPlace} />
    </MemoDialog>
  );
}
