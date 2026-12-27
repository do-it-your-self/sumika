import type { PropertyDetail } from "../api";
import { TextField } from "../form-fields/TextField";
import { NOT_BLANK, POSITIVE_NUMBER } from "./property-form";

const TEXT = { pattern: NOT_BLANK, title: "空白だけにはできません" };

/** 物件そのものについての入力欄。直すときは、今の物件を渡す。 */
export function PropertyFields({ property }: { property?: PropertyDetail }) {
  return (
    <>
      <TextField
        label="物件名"
        name="name"
        defaultValue={property?.name}
        {...TEXT}
      />
      <TextField
        label="住所"
        name="address"
        defaultValue={property?.address}
        {...TEXT}
      />
      <div className="grid grid-cols-2 gap-4">
        <TextField
          label="間取り"
          name="layout"
          defaultValue={property?.layout}
          placeholder="2LDK"
          {...TEXT}
        />
        <TextField
          label="広さ（㎡）"
          name="floorArea"
          defaultValue={property?.floor_area_m2}
          placeholder="64.8"
          inputMode="decimal"
          pattern={POSITIVE_NUMBER}
          title="0 より大きい数字で、小数は 2 桁までにしてください"
        />
      </div>
    </>
  );
}
