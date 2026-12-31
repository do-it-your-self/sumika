import { NavLink } from "react-router";
import type { InquiryMessageDetail, InquiryRoom } from "../api";
import { nameMemo } from "../memos/memo-name";
import { UnansweredCount } from "./UnansweredCount";

/** 問い合わせが届いた物件の一覧。物件ごとの行を押すと、その物件のやり取りを開く。 */
export function RoomList({ rooms }: { rooms: InquiryRoom[] }) {
  if (rooms.length === 0)
    return <p className="px-4 py-3">まだ問い合わせはありません。</p>;
  return (
    <ul
      aria-label="物件の一覧"
      className="divide-y divide-line border-line border-b"
    >
      {rooms.map((room) => (
        <li key={room.property_id}>
          <NavLink
            to={`/chat/${room.property_id}`}
            // サイドバーの左右の端まで広げる
            className="grid gap-1 px-4 py-3 hover:bg-field aria-[current=page]:bg-field"
          >
            <span className="flex items-center justify-between gap-2">
              <span className="truncate font-bold">{room.property_name}</span>
              <UnansweredCount count={room.unanswered_count} />
            </span>
            <span className="truncate text-foreground/70 text-sm">
              {describeLatest(room.messages.at(-1))}
            </span>
          </NavLink>
        </li>
      ))}
    </ul>
  );
}

/** 最後の文。ファイルかメモだけを送ったときは、その名前。 */
function describeLatest(message: InquiryMessageDetail | undefined) {
  if (!message) return "";
  if (message.body) return message.body;
  const [file] = message.files;
  if (file) return file.original_name;
  const [memo] = message.memos;
  if (memo) return nameMemo(memo.object);
  return "";
}
