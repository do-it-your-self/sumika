import {
  Building2,
  Headset,
  Heart,
  LayoutGrid,
  type LucideIcon,
  PenLine,
} from "lucide-react";
import type { ReactNode } from "react";
import { NavLink } from "react-router";
import { UnansweredCount } from "../company-chat/UnansweredCount";
import { useInquiryRooms } from "../company-chat/use-inquiry-rooms";

const ITEM_STYLE = "flex items-center gap-2 rounded-full px-3 leading-9";

/** ホーム画面のメニュー。帯の下に横に並べて、今開いている画面に色を付ける。 */
export function HomeMenu({ isCompany }: { isCompany: boolean }) {
  return (
    <nav
      aria-label="メニュー"
      className="flex flex-wrap gap-1 border-line border-b bg-white px-3 py-2 font-bold text-sm"
    >
      <MenuLink to="/" icon={LayoutGrid} name="物件一覧" />
      <button
        type="button"
        disabled
        title="お気に入り（準備中）"
        className={`${ITEM_STYLE} opacity-60`}
      >
        <Heart aria-hidden="true" className="size-5" />
        お気に入り
      </button>
      {isCompany && <ChatLink />}
      <MenuLink to="/memos" icon={PenLine} name="メモ一覧" />
      {isCompany && (
        <MenuLink to="/company" icon={Building2} name="物件の管理" />
      )}
    </nav>
  );
}

/** 会社の「チャット」。まだ返信していない問い合わせの数を添える。 */
function ChatLink() {
  const rooms = useInquiryRooms();
  const unanswered =
    rooms.data?.reduce((sum, room) => sum + room.unanswered_count, 0) ?? 0;
  return (
    <MenuLink to="/chat" icon={Headset} name="チャット">
      <UnansweredCount count={unanswered} />
    </MenuLink>
  );
}

interface MenuLinkProps {
  to: string;
  icon: LucideIcon;
  name: string;
  children?: ReactNode;
}

function MenuLink({ to, icon: Icon, name, children }: MenuLinkProps) {
  return (
    <NavLink
      to={to}
      className={`${ITEM_STYLE} hover:bg-paper aria-[current=page]:bg-wood aria-[current=page]:text-white`}
    >
      <Icon aria-hidden="true" className="size-5" />
      {name}
      {children}
    </NavLink>
  );
}
