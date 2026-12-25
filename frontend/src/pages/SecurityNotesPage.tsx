import { useParams } from "react-router";
import { PropertyName } from "../property-documents/PropertyName";
import { SecurityNoteList } from "../security-notes/SecurityNoteList";
import { UnmeasuredOpenings } from "../security-notes/UnmeasuredOpenings";
import { useSecurityNotes } from "../security-notes/use-security-notes";

/** 不動産会社が、自分の物件の、窓とドアの防犯の指摘を見る画面。 */
export function SecurityNotesPage() {
  const propertyId = Number(useParams().propertyId);
  const { data, error, isWriting, isWritingFailed } =
    useSecurityNotes(propertyId);

  if (error && !data) return <Failure reason={error.detail} />;
  return (
    <div className="mx-auto grid max-w-5xl gap-8">
      <div className="grid gap-1">
        <h1 className="font-bold text-2xl">窓とドアの防犯</h1>
        <PropertyName propertyId={propertyId} />
        <p className="text-foreground/70">
          重さは、外の地面か、下にある足場からの高さで決めています。上の階の足場、鍵、雨戸や面格子は見ていないので、「低」でも安全とは限りません。
        </p>
      </div>
      {isWritingFailed && (
        <p role="alert" className="text-alert">
          説明の文を作れませんでした。重さと測った値だけを出しています。
        </p>
      )}
      {data?.notes.length === 0 && data.unmeasured.length === 0 && (
        <p>測った窓とドアがありません</p>
      )}
      {data && (
        <>
          <SecurityNoteList
            propertyId={propertyId}
            notes={data.notes}
            isWriting={isWriting}
          />
          <UnmeasuredOpenings
            propertyId={propertyId}
            openings={data.unmeasured}
          />
        </>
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
