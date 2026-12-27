import { useMutation, useQueryClient } from "@tanstack/react-query";
import { type ReactNode, type SubmitEvent, useRef, useState } from "react";
import type { CategoryDetail, PropertyDetail } from "../api";
import { savePropertyInformationMutation } from "../api/@tanstack/react-query.gen";
import { BackButton } from "../back-arrow/BackArrow";
import { LeaveDialog } from "../back-arrow/LeaveDialog";
import { useLeaveCheck } from "../back-arrow/use-leave-check";
import { CheckListField } from "../form-fields/CheckListField";
import { showSavedProperty } from "../properties/show-saved-property";
import { readReason } from "../property-documents/explain-failure";
import { EQUIPMENT_GROUPS } from "../property-overview/equipment";
import { DealFields } from "../property-registration/DealFields";
import { PropertyFields } from "../property-registration/PropertyFields";
import { BuildingFields } from "./BuildingFields";
import { CategoryDialog } from "./CategoryDialog";
import { CategoryField } from "./CategoryField";
import { ContractFields } from "./ContractFields";
import { CostFields } from "./CostFields";
import { InformationHeader } from "./InformationHeader";
import { findConflict, readInformation } from "./read-information";
import { StationFields } from "./StationFields";

interface InformationFormProps {
  property: PropertyDetail;
  /** 保存しないで、読むだけの形に戻る */
  onCancel: () => void;
  onSaved: () => void;
}

/** 登録が済んだ物件の情報を直すフォーム。 */
export function InformationForm({
  property,
  onCancel,
  onSaved,
}: InformationFormProps) {
  const queryClient = useQueryClient();
  const [hasInput, setHasInput] = useState(false);
  const [conflict, setConflict] = useState<string>();
  const [categories, setCategories] = useState(property.categories);
  const [isChoosing, setIsChoosing] = useState(false);
  const leaveCheck = useLeaveCheck(hasInput);
  const cancelRef = useRef<HTMLDialogElement>(null);
  const mutationKey = ["savePropertyInformation", property.id];
  const saving = useMutation({
    ...savePropertyInformationMutation(),
    mutationKey,
    onSuccess: (saved) => {
      showSavedProperty(queryClient, saved);
      onSaved();
    },
  });
  const { overview } = property;

  function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    // ボタンが押せなくなる前に 2 回押されても、1 回だけ送る
    if (queryClient.isMutating({ mutationKey })) return;
    const body = readInformation(new FormData(event.currentTarget), categories);
    const found = findConflict(body.overview);
    setConflict(found);
    if (!found) saving.mutate({ path: { property_id: property.id }, body });
  }

  function noteInput() {
    setHasInput(true);
    setConflict(undefined);
    // 前に保存したときの知らせを消す
    if (!saving.isPending) saving.reset();
  }

  function toggleCategory(category: CategoryDetail) {
    setCategories((chosen) => toggle(chosen, category));
    noteInput();
  }

  function cancel() {
    // 送ったあとは、やめられない
    if (queryClient.isMutating({ mutationKey })) return;
    if (hasInput) cancelRef.current?.showModal();
    else onCancel();
  }

  let failure = conflict;
  if (saving.isError) {
    failure =
      readReason(saving.error) ??
      "保存できませんでした。入力と通信の状態を確かめて、もう一度試してください";
  }

  return (
    <>
      <LeaveDialog
        {...leaveCheck}
        question="保存しないで、ほかの画面へ移りますか？"
        name="保存しないで移る"
      />
      <LeaveDialog
        ref={cancelRef}
        question="保存しないで、編集をやめますか？"
        name="保存しないでやめる"
        onLeave={onCancel}
      />
      {/* 検索欄の入力が、物件の情報の入力に混ざらないように、フォームの外に置く */}
      {isChoosing && (
        <CategoryDialog
          chosen={categories}
          onToggle={toggleCategory}
          onClose={() => setIsChoosing(false)}
        />
      )}
      <div className="mb-6">
        <InformationHeader property={property}>
          <BackButton name="やめる" onBack={cancel} />
        </InformationHeader>
      </div>
      <form
        aria-label="物件の情報"
        onSubmit={submit}
        onChange={noteInput}
        className="mx-auto max-w-5xl"
      >
        <fieldset disabled={saving.isPending} className="grid min-w-0 gap-6">
          <Part title="基本">
            <PropertyFields property={property} />
            <DealFields property={property} />
            <CategoryField
              chosen={categories}
              onOpen={() => setIsChoosing(true)}
            />
          </Part>
          <Part title="交通">
            <StationFields
              stations={overview.stations ?? []}
              onChange={noteInput}
            />
          </Part>
          <Part title="費用">
            <CostFields overview={overview} />
          </Part>
          <Part title="建物">
            <BuildingFields overview={overview} />
          </Part>
          <Part title="契約">
            <ContractFields overview={overview} />
          </Part>
          <Part title="設備">
            {EQUIPMENT_GROUPS.map(({ name, choices }) => (
              <CheckListField
                key={name}
                label={name}
                name="equipment"
                choices={choices}
                defaultValues={overview.equipment}
              />
            ))}
          </Part>
        </fieldset>
        {/* 長いフォームのどこを直していても、すぐに保存できるようにする */}
        <div className="sticky bottom-0 flex flex-wrap items-center justify-end gap-x-6 gap-y-2 bg-background py-4">
          <p role="alert" className="wrap-anywhere text-alert text-sm">
            {failure}
          </p>
          <p role="status" className="text-sm">
            {saving.isPending && "保存しています"}
          </p>
          <button
            type="submit"
            disabled={saving.isPending}
            className="rounded-lg bg-accent px-5 py-3 font-bold text-background disabled:opacity-60"
          >
            保存する
          </button>
        </div>
      </form>
    </>
  );
}

/** 付けたり外したりしても、作った順に並べる。 */
function toggle(chosen: CategoryDetail[], category: CategoryDetail) {
  const others = chosen.filter(({ id }) => id !== category.id);
  if (others.length < chosen.length) return others;
  return [...chosen, category].sort((a, b) => a.id - b.id);
}

function Part({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="grid min-w-0 gap-5 rounded-2xl bg-panel p-4 sm:p-6">
      <h3 className="font-bold text-xl">{title}</h3>
      {children}
    </section>
  );
}
