import {
  Building2,
  Heart,
  LayoutGrid,
  type LucideIcon,
  MessageSquareText,
  PenLine,
} from "lucide-react";
import { NavLink } from "react-router";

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
      <MenuLink
        to="/conversations"
        icon={MessageSquareText}
        name="AIチャット履歴"
      />
      <MenuLink to="/memos" icon={PenLine} name="メモ一覧" />
      {isCompany && (
        <MenuLink to="/company" icon={Building2} name="物件の管理" />
      )}
    </nav>
  );
}

interface MenuLinkProps {
  to: string;
  icon: LucideIcon;
  name: string;
}

function MenuLink({ to, icon: Icon, name }: MenuLinkProps) {
  return (
    <NavLink
      to={to}
      className={`${ITEM_STYLE} hover:bg-paper aria-[current=page]:bg-wood aria-[current=page]:text-white`}
    >
      <Icon aria-hidden="true" className="size-5" />
      {name}
    </NavLink>
  );
}
