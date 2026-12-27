import type { PropertyOverview } from "../api";
import { SelectField } from "../form-fields/SelectField";
import { TextField } from "../form-fields/TextField";
import {
  BUILDING_TYPES,
  DIRECTIONS,
  STRUCTURES,
  toChoices,
} from "../property-overview/labels";
import { POSITIVE_WHOLE } from "./read-information";

/** 建物と、その中での部屋の位置の欄。 */
export function BuildingFields({ overview }: { overview: PropertyOverview }) {
  return (
    <div className="grid gap-5 sm:grid-cols-2">
      <SelectField
        label="種別"
        name="building_type"
        choices={toChoices(BUILDING_TYPES)}
        defaultValue={overview.building_type ?? ""}
      />
      <SelectField
        label="構造"
        name="structure"
        choices={toChoices(STRUCTURES)}
        defaultValue={overview.structure ?? ""}
      />
      <TextField
        label="建物の階数"
        name="building_floors"
        required={false}
        defaultValue={overview.building_floors ?? ""}
        inputMode="numeric"
        {...POSITIVE_WHOLE}
      />
      <TextField
        label="部屋の階"
        name="floor"
        required={false}
        defaultValue={overview.floor ?? ""}
        inputMode="numeric"
        {...POSITIVE_WHOLE}
      />
      <TextField
        label="築年月"
        name="built_month"
        type="month"
        required={false}
        defaultValue={overview.built_month ?? ""}
        // 年と月を選ぶ欄が無いブラウザーでは、文字で入れる
        placeholder="2018-10"
        pattern="(18|19|20)[0-9]{2}-(0[1-9]|1[0-2])"
        title="2018-10 の形で入れてください"
        min="1800-01"
        max="2099-12"
      />
      <SelectField
        label="向き"
        name="direction"
        choices={toChoices(DIRECTIONS)}
        defaultValue={overview.direction ?? ""}
      />
      <TextField
        label="総戸数"
        name="total_units"
        required={false}
        defaultValue={overview.total_units?.toLocaleString("ja-JP")}
        inputMode="numeric"
        pattern="[1-9１-９][0-9０-９,，]{0,5}"
        title="1 以上の数字で入れてください"
      />
      <TextField
        label="駐車場"
        name="parking"
        required={false}
        defaultValue={overview.parking ?? ""}
        placeholder="空きあり（月 15,000 円）"
        maxLength={500}
      />
    </div>
  );
}
