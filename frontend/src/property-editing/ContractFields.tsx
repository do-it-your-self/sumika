import { useState } from "react";
import type { PropertyOverview } from "../api";
import { CheckListField } from "../form-fields/CheckListField";
import { SelectField } from "../form-fields/SelectField";
import { TextField } from "../form-fields/TextField";
import {
  CONDITIONS,
  CONTRACT_TYPES,
  MOVE_IN,
  toChoices,
  transactionRoles,
} from "../property-overview/labels";

/** 契約の欄。 */
export function ContractFields({ overview }: { overview: PropertyOverview }) {
  // 同じフォームで賃貸か売却かを変えられるので、どちらの呼び方も書く
  const roles = { ...transactionRoles("rent"), owner: "貸主・売主" };
  const [moveIn, setMoveIn] = useState<string>(overview.move_in ?? "");

  return (
    <>
      <div className="grid gap-5 sm:grid-cols-2">
        <SelectField
          label="入居できる時期"
          name="move_in"
          choices={toChoices(MOVE_IN)}
          value={moveIn}
          onChange={({ target }) => setMoveIn(target.value)}
        />
        {moveIn === "scheduled" && (
          <TextField
            label="入居できる日"
            name="move_in_on"
            type="date"
            defaultValue={overview.move_in_on ?? ""}
            min="2000-01-01"
            // 上限が無いと、年が 6 桁まで入る
            max="9998-12-31"
          />
        )}
        <SelectField
          label="取引態様"
          name="transaction_role"
          choices={toChoices(roles)}
          defaultValue={overview.transaction_role ?? ""}
        />
        <SelectField
          label="契約の種類"
          name="contract_type"
          choices={toChoices(CONTRACT_TYPES)}
          defaultValue={overview.contract_type ?? ""}
        />
        <TextField
          label="契約の期間"
          name="contract_period"
          required={false}
          defaultValue={overview.contract_period ?? ""}
          placeholder="2 年"
          maxLength={500}
        />
      </div>
      <CheckListField
        label="入居の条件"
        name="conditions"
        choices={toChoices(CONDITIONS)}
        defaultValues={overview.conditions}
      />
    </>
  );
}
