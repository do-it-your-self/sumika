import { useState } from "react";
import { ChoiceField } from "../form-fields/ChoiceField";
import { TextField } from "../form-fields/TextField";
import { DealFields } from "./DealFields";
import { toDateTimeInput } from "./property-form";

/** 価格と、いつから誰に見せるかの入力欄。 */
export function ListingFields() {
  // 登録した物件が、すぐにホームの一覧に出るようにしておく
  const [published, setPublished] = useState("yes");
  const [openedAt] = useState(() => toDateTimeInput(new Date()));

  return (
    <>
      <DealFields />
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
