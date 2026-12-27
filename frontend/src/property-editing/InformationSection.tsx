import { Pencil } from "lucide-react";
import { type MouseEvent, useState } from "react";
import type { PropertyDetail } from "../api";
import {
  listHighlights,
  listTabs,
} from "../property-overview/describe-overview";
import { PropertyOverviewSection } from "../property-overview/PropertyOverviewSection";
import { InformationForm } from "./InformationForm";
import { InformationHeader } from "./InformationHeader";

/** 物件の情報を読むだけの形で出し、「Edit」を押すと、直すフォームに切り替える。 */
export function InformationSection({ property }: { property: PropertyDetail }) {
  const [mode, setMode] = useState<"view" | "edit" | "saved">("view");

  if (mode === "edit") {
    return (
      <InformationForm
        property={property}
        onCancel={() => setMode("view")}
        onSaved={() => setMode("saved")}
      />
    );
  }

  function edit(event: MouseEvent) {
    // 「やめる」を続けて 2 回押したときに、フォームを開き直さないようにする
    if (event.detail <= 1) setMode("edit");
  }

  const isEmpty =
    listHighlights(property.overview).length === 0 &&
    listTabs(property).length === 0;
  return (
    <div className="grid gap-6">
      <InformationHeader property={property}>
        <button
          type="button"
          onClick={edit}
          className="flex w-fit items-center gap-1.5 rounded-full bg-field px-4 text-sm leading-10 hover:bg-foreground/20"
        >
          <Pencil aria-hidden="true" className="size-4" />
          Edit
        </button>
        <p role="status" className="text-sm">
          {mode === "saved" && "保存しました"}
        </p>
      </InformationHeader>
      {isEmpty && (
        <p className="mx-auto w-full max-w-5xl text-foreground/70">
          詳しい情報は、まだ入力していません
        </p>
      )}
      {!isEmpty && <PropertyOverviewSection property={property} />}
    </div>
  );
}
