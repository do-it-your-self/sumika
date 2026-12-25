import { CircleCheck } from "lucide-react";
import { Link } from "react-router";
import type { PropertyDetail } from "../api";
import { describeHidden } from "../properties/describe-property";
import { focusOnShow } from "./focus-on-show";

/** 登録できたことを知らせる画面。 */
export function RegistrationComplete({
  property,
}: {
  property: PropertyDetail;
}) {
  const hidden = describeHidden(property);

  return (
    <div className="mx-auto grid w-full max-w-2xl justify-items-center gap-6 rounded-2xl bg-panel px-4 py-16 text-center">
      <CircleCheck aria-hidden="true" className="size-12 text-accent" />
      <div className="grid gap-2">
        <h1
          ref={focusOnShow}
          tabIndex={-1}
          className="font-bold text-2xl outline-none"
        >
          物件を登録しました
        </h1>
        <p className="wrap-anywhere">{property.name}</p>
      </div>
      {hidden && (
        <p className="text-sm">
          ホームの一覧には出ません（{hidden}）。
          <Link to="/company" className="underline">
            会社の管理画面
          </Link>
          で見られます
        </p>
      )}
      <Link
        to="/"
        className="rounded-lg bg-accent px-5 py-3 font-bold text-background"
      >
        ホームへ戻る
      </Link>
    </div>
  );
}
