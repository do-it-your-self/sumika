import { Plus, X } from "lucide-react";
import { useState } from "react";
import type { Station } from "../api";
import { TextField } from "../form-fields/TextField";
import { NOT_BLANK } from "../property-registration/property-form";
import { POSITIVE_WHOLE } from "./read-information";

/** API が受け付ける駅の数 */
const MAX_STATIONS = 10;

interface StationFieldsProps {
  stations: Station[];
  /** 駅を足したり外したりしたとき */
  onChange: () => void;
}

/** 最寄りの駅の欄。いくつでも足せる。 */
export function StationFields({ stations, onChange }: StationFieldsProps) {
  const [rows, setRows] = useState<{ key: number; station?: Station }[]>(() =>
    stations.map((station, key) => ({ key, station })),
  );
  const [nextKey, setNextKey] = useState(stations.length);

  function add() {
    setRows([...rows, { key: nextKey }]);
    setNextKey(nextKey + 1);
    onChange();
  }

  function remove(key: number) {
    setRows(rows.filter((row) => row.key !== key));
    onChange();
  }

  return (
    <div className="grid gap-6">
      {rows.map(({ key, station }, index) => (
        <fieldset
          key={key}
          className="grid min-w-0 grid-cols-[1fr_auto] items-end gap-x-2 gap-y-4 sm:grid-cols-[2fr_2fr_1fr_auto]"
        >
          <legend className="sr-only">駅 {index + 1}</legend>
          <div className="col-span-2 sm:col-span-1">
            <TextField
              label="路線"
              name="line"
              required={false}
              defaultValue={station?.line ?? ""}
              maxLength={500}
            />
          </div>
          <div className="col-span-2 sm:col-span-1">
            <TextField
              label="駅"
              name="stationName"
              defaultValue={station?.name}
              maxLength={500}
              pattern={NOT_BLANK}
              title="空白だけにはできません"
            />
          </div>
          <TextField
            label="徒歩（分）"
            name="walkMinutes"
            required={false}
            defaultValue={station?.walk_minutes ?? ""}
            inputMode="numeric"
            {...POSITIVE_WHOLE}
          />
          <button
            type="button"
            aria-label={`駅 ${index + 1} を外す`}
            title="外す"
            onClick={() => remove(key)}
            className="grid size-12 place-items-center rounded-lg hover:bg-field"
          >
            <X aria-hidden="true" className="size-5" />
          </button>
        </fieldset>
      ))}
      {rows.length < MAX_STATIONS && (
        <button
          type="button"
          onClick={add}
          className="flex items-center gap-2 justify-self-start rounded-lg border border-line px-4 leading-10 hover:bg-field"
        >
          <Plus aria-hidden="true" className="size-4" />
          駅を追加
        </button>
      )}
    </div>
  );
}
