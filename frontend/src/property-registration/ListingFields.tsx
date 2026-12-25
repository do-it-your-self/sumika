import { useState } from "react";
import { ChoiceField } from "../form-fields/ChoiceField";
import { TextField } from "../form-fields/TextField";
import { toDateTimeInput, WHOLE_NUMBER } from "./property-form";

/** 価格と、いつから誰に見せるかの入力欄。 */
export function ListingFields() {
  const [dealType, setDealType] = useState("rent");
  // 登録した物件が、すぐにホームの一覧に出るようにしておく
  const [published, setPublished] = useState("yes");
  const [openedAt] = useState(() => toDateTimeInput(new Date()));

  let priceLabel = "価格（円）";
  if (dealType === "rent") priceLabel = "価格（1 か月、円）";

  return (
    <>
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
      <ChoiceField
        label="公開"
        name="published"
        choices={[
          { value: "yes", label: "公開" },
          { value: "no", label: "非公開" },
        ]}
        value={published}
        onChange={setPublished}
      />
      <TextField
        label="掲載開始日時"
        name="listedAt"
        type="datetime-local"
        defaultValue={openedAt}
        // API が受け付ける範囲
        min="2000-01-02T00:00"
        // 上限が無いと、年が 6 桁まで入り、続けて打った月と日がずれる
        max="9998-12-31T23:59"
      />
    </>
  );
}
