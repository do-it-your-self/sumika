import { ArrowLeft } from "lucide-react";
import type { MouseEvent } from "react";
import { Link } from "react-router";

const STYLE =
  "flex w-fit items-center gap-1.5 rounded-full bg-field px-4 text-foreground text-sm leading-10 hover:bg-foreground/20";

interface BackLinkProps {
  /** 戻る先の URL */
  to: string;
  /** 戻る先が分かる名前。「ホームへ戻る」など */
  name: string;
  className?: string;
}

/** 画面の左上に置く、前の画面へ戻るリンク。 */
export function BackLink({ to, name, className = "" }: BackLinkProps) {
  return (
    <Link to={to} className={`${STYLE} ${className}`}>
      <ArrowLeft aria-hidden="true" className="size-4" />
      {name}
    </Link>
  );
}

interface BackButtonProps {
  name: string;
  onBack: () => void;
}

/** 画面の左上に置く、URL を変えずに前へ戻るときや、戻る前に確かめるときのボタン。 */
export function BackButton({ name, onBack }: BackButtonProps) {
  function goBack(event: MouseEvent) {
    // 続けて 2 回押したときに、2 つ前まで戻らないようにする
    if (event.detail <= 1) onBack();
  }

  return (
    <button type="button" onClick={goBack} className={STYLE}>
      <ArrowLeft aria-hidden="true" className="size-4" />
      {name}
    </button>
  );
}
