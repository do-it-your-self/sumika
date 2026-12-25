import {
  Building2,
  Heart,
  LayoutGrid,
  type LucideIcon,
  MessageSquareText,
  PenLine,
} from "lucide-react";
import { Link } from "react-router";

const ITEM_STYLE =
  "flex items-center gap-2 rounded-full px-3 leading-9 lg:rounded-2xl lg:px-2";

/** ホーム画面のメニュー。広い画面では左に縦に、狭い画面では帯の下に並べる。 */
export function HomeMenu({ isCompany }: { isCompany: boolean }) {
  return (
    <nav
      aria-label="メニュー"
      className="flex flex-wrap gap-1 border-line bg-white px-3 py-2 font-bold text-sm max-lg:border-b lg:w-64 lg:shrink-0 lg:flex-col lg:border-r lg:p-4"
    >
      <MenuLink to="/" icon={LayoutGrid} name="物件一覧" isCurrent />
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
        <MenuLink to="/company" icon={Building2} name="会社の管理画面" />
      )}
    </nav>
  );
}

interface MenuLinkProps {
  to: string;
  icon: LucideIcon;
  name: string;
  /** 今開いている画面か */
  isCurrent?: boolean;
}

function MenuLink({ to, icon: Icon, name, isCurrent }: MenuLinkProps) {
  let current: "page" | undefined;
  if (isCurrent) current = "page";
  return (
    <Link
      to={to}
      aria-current={current}
      className={`${ITEM_STYLE} hover:bg-paper aria-[current=page]:bg-wood aria-[current=page]:text-white`}
    >
      <Icon aria-hidden="true" className="size-5" />
      {name}
    </Link>
  );
}
