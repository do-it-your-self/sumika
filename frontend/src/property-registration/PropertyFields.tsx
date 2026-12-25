import { TextField } from "../form-fields/TextField";
import { NOT_BLANK, POSITIVE_NUMBER } from "./property-form";

const TEXT = { pattern: NOT_BLANK, title: "空白だけにはできません" };

/** 物件そのものについての入力欄。 */
export function PropertyFields() {
  return (
    <>
      <TextField label="物件名" name="name" {...TEXT} />
      <TextField label="住所" name="address" {...TEXT} />
      <div className="grid grid-cols-2 gap-4">
        <TextField label="間取り" name="layout" placeholder="2LDK" {...TEXT} />
        <TextField
          label="広さ（㎡）"
          name="floorArea"
          placeholder="64.8"
          inputMode="decimal"
          pattern={POSITIVE_NUMBER}
          title="0 より大きい数字で、小数は 2 桁までにしてください"
        />
      </div>
    </>
  );
}
