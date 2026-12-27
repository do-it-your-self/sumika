import type { UnmeasuredOpening } from "../api";
import { ObjectLinks } from "../conversation-history/ObjectLinks";
import { returnTo } from "../viewing/place-to-return";

interface UnmeasuredOpeningsProps {
  propertyId: number;
  openings: UnmeasuredOpening[];
}

/** 重さを決められない窓やドア。「低」と取り違えないように、分けて出す。 */
export function UnmeasuredOpenings({
  propertyId,
  openings,
}: UnmeasuredOpeningsProps) {
  if (openings.length === 0) return null;
  return (
    <section className="grid gap-3">
      <h4 className="font-bold text-lg">重さを決められないもの</h4>
      <p className="text-foreground/70">
        外の地面からの高さを測れていません。室内のドアも入ります。
      </p>
      <ObjectLinks
        propertyId={propertyId}
        objects={openings}
        state={returnTo(`/company/properties/${propertyId}/security`)}
      />
    </section>
  );
}
