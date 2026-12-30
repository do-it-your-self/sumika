import { NavLink } from "react-router";
import type { InquiryRoom } from "../api";
import { UnansweredCount } from "./UnansweredCount";

/** 問い合わせが届いた物件の一覧。行を押すと、その物件のやり取りを開く。 */
export function RoomList({ rooms }: { rooms: InquiryRoom[] }) {
  if (rooms.length === 0) return <p>まだ問い合わせはありません。</p>;
  return (
    <ul aria-label="物件の一覧" className="grid gap-1">
      {rooms.map((room) => (
        <li key={room.property_id}>
          <NavLink
            to={`/chat/${room.property_id}`}
            className="grid gap-1 rounded-lg bg-panel px-4 py-3 hover:bg-field aria-[current=page]:bg-field"
          >
            <span className="flex items-center justify-between gap-2">
              <span className="truncate font-bold">{room.property_name}</span>
              <UnansweredCount count={room.unanswered_count} />
            </span>
            <span className="truncate text-foreground/70 text-sm">
              {room.messages.at(-1)?.body}
            </span>
          </NavLink>
        </li>
      ))}
    </ul>
  );
}
