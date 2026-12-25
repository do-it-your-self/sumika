import {
  Building2,
  Heart,
  LayoutGrid,
  type LucideIcon,
  MessageSquareText,
  PenLine,
  Plus,
} from "lucide-react";
import { NavLink } from "react-router";

const ITEM_STYLE =
  "flex items-center gap-2 rounded-full px-3 leading-9 lg:rounded-2xl lg:px-2";

/** ホーム画面のメニュー。今開いている画面に色を付ける。広い画面では左に縦に、狭い画面では帯の下に並べる。 */
export function HomeMenu({ isCompany }: { isCompany: boolean }) {
  return (
    <nav
      aria-label="メニュー"
      className="flex flex-wrap gap-1 border-line bg-white px-3 py-2 font-bold text-sm max-lg:border-b lg:w-64 lg:shrink-0 lg:flex-col lg:border-r lg:p-4"
    >
      {isCompany && (
        <NavLink
          to="/properties/new"
          className="flex items-center justify-center gap-2 rounded-2xl border-2 border-wood/50 border-dashed px-3 py-1 text-wood leading-9 hover:border-wood hover:bg-paper aria-[current=page]:border-wood aria-[current=page]:bg-wood aria-[current=page]:text-white max-lg:w-full lg:mb-3 lg:py-3"
        >
          <Plus aria-hidden="true" className="size-5" />
          物件を登録する
        </NavLink>
      )}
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
      <MenuLink to="/memos" icon={PenLine} name="メモの一覧" />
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
