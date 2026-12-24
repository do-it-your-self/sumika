import { useMutation, useQueryClient } from "@tanstack/react-query";
import { type SubmitEvent, useState } from "react";
import { Link, useNavigate } from "react-router";
import {
  createPropertyMutation,
  listCompanyPropertiesQueryKey,
} from "../api/@tanstack/react-query.gen";
import { ChoiceField } from "../form-fields/ChoiceField";
import { TextField } from "../form-fields/TextField";
import {
  describeFailure,
  POSITIVE_NUMBER,
  readNewProperty,
  toDateTimeInput,
  WHOLE_NUMBER,
} from "../properties/property-form";
import { ScanPicker } from "../properties/ScanPicker";

/** 不動産会社が、物件を登録する画面。 */
export function NewPropertyPage() {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const [dealType, setDealType] = useState("rent");
  const [published, setPublished] = useState("no");
  const [openedAt] = useState(() => toDateTimeInput(new Date()));
  const [noScan, setNoScan] = useState(false);
  const registration = useMutation({
    ...createPropertyMutation(),
    onSuccess: async () => {
      await queryClient.invalidateQueries({
        queryKey: listCompanyPropertiesQueryKey(),
      });
      navigate("/company");
    },
  });

  function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    // 押した直後は、まだボタンが押せる。続けて押しても、1 回だけ登録する
    if (queryClient.isMutating()) return;
    const body = readNewProperty(new FormData(event.currentTarget));
    setNoScan(body.scans.length === 0);
    if (body.scans.length > 0) registration.mutate({ body });
  }

  let priceLabel = "価格（円）";
  if (dealType === "rent") priceLabel = "価格（1 か月、円）";

  return (
    <form
      onSubmit={submit}
      onChange={() => setNoScan(false)}
      className="mx-auto grid max-w-5xl grid-cols-1 items-start gap-6 lg:grid-cols-2"
    >
      <section className="grid gap-5 rounded-2xl bg-panel p-4 sm:p-6">
        <h1 className="font-bold text-2xl">物件を登録する</h1>
        <TextField label="物件名" name="name" />
        <TextField label="住所" name="address" />
        <ChoiceField
          label="賃貸か売却か"
          name="dealType"
          choices={[
            { value: "rent", label: "賃貸" },
            { value: "sale", label: "売却" },
          ]}
          value={dealType}
          onChange={setDealType}
        />
        <TextField
          label={priceLabel}
          name="price"
          required={false}
          placeholder="未定"
          inputMode="numeric"
          pattern={WHOLE_NUMBER}
          title="数字で入れてください"
        />
        <div className="grid grid-cols-2 gap-4">
          <TextField label="間取り" name="layout" placeholder="2LDK" />
          <TextField
            label="広さ（㎡）"
            name="floorArea"
            placeholder="64.8"
            inputMode="decimal"
            pattern={POSITIVE_NUMBER}
            title="0 より大きい数字で、小数は 2 桁までにしてください"
          />
        </div>
        <ChoiceField
          label="公開"
          name="published"
          choices={[
            { value: "no", label: "非公開" },
            { value: "yes", label: "公開" },
          ]}
          value={published}
          onChange={setPublished}
        />
        <TextField
          label="掲載開始日時"
          name="listedAt"
          type="datetime-local"
          defaultValue={openedAt}
          // 上限が無いと、年が 6 桁まで入り、続けて打った月と日がずれる
          max="9999-12-31T23:59"
        />
      </section>
      <div className="grid gap-6">
        <section className="grid gap-5 rounded-2xl bg-panel p-4 sm:p-6">
          <h2 className="font-bold text-xl">内見で見せるスキャン</h2>
          <ScanPicker />
        </section>
        <div className="grid gap-2">
          {/* 文が出てもボタンが動かないように、場所を空けておく */}
          <p role="alert" className="min-h-10 text-red-300 text-sm">
            {noScan && "見せるスキャンを選んでください"}
            {!noScan &&
              registration.isError &&
              describeFailure(registration.error)}
          </p>
          <div className="flex items-center gap-6">
            <button
              type="submit"
              disabled={registration.isPending}
              className="rounded-lg bg-accent px-5 py-3 font-bold text-background disabled:opacity-60"
            >
              登録する
            </button>
            <Link to="/company" className="leading-10 underline">
              やめる
            </Link>
          </div>
        </div>
      </div>
    </form>
  );
}
