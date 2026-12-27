import type { Fee, PropertyOverview } from "../api";
import { TextAreaField } from "../form-fields/TextAreaField";
import { TextField } from "../form-fields/TextField";
import { FeeField } from "./FeeField";

/** 賃料や価格のほかにかかる費用の欄。 */
export function CostFields({ overview }: { overview: PropertyOverview }) {
  return (
    <>
      <div className="grid gap-5 sm:grid-cols-2">
        <FeeField
          label="管理費・共益費（1 か月）"
          name="management_fee_yen"
          fee={asFee(overview.management_fee_yen)}
          onlyYen
        />
        <FeeField label="敷金" name="deposit" fee={overview.deposit} />
        <FeeField label="礼金" name="key_money" fee={overview.key_money} />
        <FeeField
          label="保証金"
          name="guarantee_deposit"
          fee={overview.guarantee_deposit}
        />
        <FeeField
          label="更新料"
          name="renewal_fee"
          fee={overview.renewal_fee}
        />
        <TextField
          label="火災保険"
          name="fire_insurance"
          required={false}
          defaultValue={overview.fire_insurance ?? ""}
          placeholder="2 年 21,500 円"
          maxLength={500}
        />
        <TextField
          label="保証会社"
          name="guarantor_company"
          required={false}
          defaultValue={overview.guarantor_company ?? ""}
          placeholder="必要（初回 30%）"
          maxLength={500}
        />
      </div>
      <TextAreaField
        label="ほかの諸費用"
        name="other_costs"
        rows={3}
        defaultValue={overview.other_costs ?? ""}
        placeholder="鍵交換 16,500 円"
        maxLength={500}
      />
    </>
  );
}

function asFee(yen: number | null | undefined): Fee | null {
  if (typeof yen !== "number") return null;
  return { unit: "yen", amount: yen };
}
