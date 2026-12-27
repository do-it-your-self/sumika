import { useState } from "react";
import type { PropertyDetail } from "../api";
import { ChoiceField } from "../form-fields/ChoiceField";
import { TextField } from "../form-fields/TextField";
import { WHOLE_NUMBER } from "./property-form";

/** 賃貸か売却かと、価格の入力欄。直すときは、今の物件を渡す。渡さなければ、賃貸か売却かは選ばれていない。 */
export function DealFields({ property }: { property?: PropertyDetail }) {
  const [dealType, setDealType] = useState<string | undefined>(
    property?.deal_type,
  );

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
        defaultValue={property?.price_yen?.toLocaleString("ja-JP")}
        placeholder="-"
        inputMode="numeric"
        pattern={WHOLE_NUMBER}
        title="数字で入れてください"
      />
    </>
  );
}
