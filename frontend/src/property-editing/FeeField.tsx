import { useState } from "react";
import type { Fee } from "../api";
import { WHOLE_NUMBER } from "../property-registration/property-form";
import { MONTHS } from "./read-information";

interface FeeFieldProps {
  label: string;
  /** フォームでの名前。後ろに -unit と -amount を付けて使う */
  name: string;
  fee: Fee | null | undefined;
  /** 円でしか決めない費用か */
  onlyYen?: boolean;
}

/** 費用の欄。「なし」か、金額か、賃料の何か月分かを選んでから、数字を入れる。 */
export function FeeField({ label, name, fee, onlyYen = false }: FeeFieldProps) {
  const [unit, setUnit] = useState(chooseUnit(fee));

  return (
    <fieldset className="min-w-0">
      <legend className="mb-2 text-sm text-foreground/70">{label}</legend>
      <div className="grid grid-cols-2 gap-2">
        <select
          name={`${name}-unit`}
          aria-label={`${label}の決め方`}
          value={unit}
          onChange={({ target }) => setUnit(target.value)}
          className="h-12 min-w-0 rounded-lg bg-field px-4"
        >
          <option value="">未入力</option>
          <option value="none">なし</option>
          {!onlyYen && <option value="months">か月分</option>}
          <option value="yen">円</option>
        </select>
        {unit === "months" && (
          <input
            key="months"
            name={`${name}-amount`}
            aria-label={`${label}（か月分）`}
            defaultValue={amountIn("months", fee)}
            placeholder="1"
            required
            inputMode="decimal"
            pattern={MONTHS}
            title="数字で、小数は 1 桁までにしてください"
            className="h-12 min-w-0 rounded-lg bg-field px-4"
          />
        )}
        {unit === "yen" && (
          <input
            key="yen"
            name={`${name}-amount`}
            aria-label={`${label}（円）`}
            defaultValue={amountIn("yen", fee)}
            placeholder="8,000"
            required
            inputMode="numeric"
            pattern={WHOLE_NUMBER}
            title="数字で入れてください"
            className="h-12 min-w-0 rounded-lg bg-field px-4"
          />
        )}
      </div>
    </fieldset>
  );
}

function chooseUnit(fee: Fee | null | undefined): string {
  if (!fee) return "";
  if (fee.amount === 0) return "none";
  return fee.unit;
}

/** 同じ決め方で入っている数字。決め方を変えたら、前の数字は使わない。 */
function amountIn(unit: Fee["unit"], fee: Fee | null | undefined) {
  if (!fee || fee.unit !== unit || fee.amount === 0) return undefined;
  return fee.amount.toLocaleString("ja-JP");
}
