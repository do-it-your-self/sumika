import { Navigate, useParams } from "react-router";
import { SecurityNoteList } from "../security-notes/SecurityNoteList";
import { useSecurityNotes } from "../security-notes/use-security-notes";

/** 不動産会社が、自分の物件の、窓とドアの防犯の指摘を見る画面。 */
export function SecurityNotesPage() {
  const propertyId = Number(useParams().propertyId);
  const { data, error, isWriting, isWritingFailed } =
    useSecurityNotes(propertyId);

  if (error && !data) return <Failure reason={error.detail} />;
  // 高さの値が 1 つも無ければ、指摘を作れない。設定にも出ていないので、物件に戻す
  if (data?.notes.length === 0)
    return <Navigate to={`/company/properties/${propertyId}`} replace />;
  return (
    <div className="mx-auto grid max-w-5xl gap-8">
      <div>
        <h3 className="sr-only">窓とドアの防犯</h3>
        <p className="text-foreground/70">
          高さが分かっている窓とドアだけを並べています。重さは、外の地面か、下にある足場からの高さで決めています。上の階の足場、鍵、雨戸や面格子は見ていないので、「低」でも安全とは限りません。
        </p>
      </div>
      {isWritingFailed && (
        <p role="alert" className="text-alert">
          説明の文を作れませんでした。重さと根拠だけを出しています。
        </p>
      )}
      {data && (
        <SecurityNoteList
          propertyId={propertyId}
          notes={data.notes}
          isWriting={isWriting}
        />
      )}
    </div>
  );
}

/** reason は、API が返した理由。つながらなかったときは、文ではない。 */
function Failure({ reason }: { reason: unknown }) {
  let message =
    "防犯の指摘を読み込めませんでした。時間をおいて、画面を読み込み直してください";
  if (typeof reason === "string") message = reason;
  return (
    <p role="alert" className="mx-auto max-w-5xl text-alert">
      {message}
    </p>
  );
}
