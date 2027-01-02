import { TextField } from "../form-fields/TextField";
import { POSITIVE_WHOLE } from "../property-editing/read-information";
import { readNumber } from "../property-registration/property-form";
import { StepButtons } from "./StepButtons";

interface FloorCountStepProps {
  floorCount: number;
  onDecide: (floorCount: number) => void;
}

/** 家の階数を決める。この数まで、間取り図を選べる。 */
export function FloorCountStep({ floorCount, onDecide }: FloorCountStepProps) {
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        const form = new FormData(event.currentTarget);
        onDecide(readNumber(String(form.get("floor-count"))));
      }}
      className="grid gap-6"
    >
      <div className="w-40">
        <TextField
          label="家の階数"
          name="floor-count"
          defaultValue={floorCount}
          inputMode="numeric"
          {...POSITIVE_WHOLE}
        />
      </div>
      <StepButtons next="次へ" />
    </form>
  );
}
