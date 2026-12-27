import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import type { ShowableScan } from "../api";
import { listShowableScansOptions } from "../api/@tanstack/react-query.gen";
import { TextField } from "../form-fields/TextField";
import { PhotoImage } from "../photos/PhotoImage";

/** 物件に付けるスキャンを選ぶ欄。選んだものは、フォームの splat、label-番号、default に入る。 */
export function ScanPicker() {
  const scans = useQuery(listShowableScansOptions());
  // 選んだ順に並ぶ、Splat のファイルの番号
  const [chosen, setChosen] = useState<number[]>([]);
  const [preferred, setPreferred] = useState<number>();

  // 選んだ 1 つ目を、最初に見せるものにしておく。選び直したものを外したときも、ここに戻る
  let shownFirst = chosen[0];
  if (preferred && chosen.includes(preferred)) shownFirst = preferred;

  function toggle(id: number) {
    if (chosen.includes(id)) setChosen(chosen.filter((other) => other !== id));
    else setChosen([...chosen, id]);
  }

  // 読み直しに失敗しただけなら、選んだものと、付けた名前を残す
  if (scans.isLoadingError) {
    return (
      <p role="alert" className="text-alert">
        スキャンを読み込めませんでした。時間をおいて、画面を読み込み直してください
      </p>
    );
  }
  if (scans.data?.length === 0)
    return <p>見せられるスキャンがまだありません</p>;
  return (
    <ul className="grid gap-3">
      {scans.data?.map((scan) => (
        <li key={scan.splat_file_id} className="rounded-lg bg-background">
          <ScanChoice
            scan={scan}
            checked={chosen.includes(scan.splat_file_id)}
            onToggle={() => toggle(scan.splat_file_id)}
          />
          {chosen.includes(scan.splat_file_id) && (
            <div className="grid gap-4 px-4 pb-4">
              <TextField
                label="内見の画面に出す名前"
                name={`label-${scan.splat_file_id}`}
                placeholder="1 階と 2 階"
              />
              <label
                hidden={chosen.length === 1}
                className="flex cursor-pointer items-center gap-3"
              >
                <input
                  type="radio"
                  name="default"
                  value={scan.splat_file_id}
                  checked={scan.splat_file_id === shownFirst}
                  onChange={() => setPreferred(scan.splat_file_id)}
                  className="size-5 accent-accent"
                />
                最初に見せる
              </label>
            </div>
          )}
        </li>
      ))}
    </ul>
  );
}

interface ScanChoiceProps {
  scan: ShowableScan;
  checked: boolean;
  onToggle: () => void;
}

/** スキャン 1 つ。写真と名前のどこを押しても、選んだり外したりできる。 */
function ScanChoice({ scan, checked, onToggle }: ScanChoiceProps) {
  return (
    <label className="flex cursor-pointer flex-wrap items-center gap-4 p-4">
      <input
        type="checkbox"
        name="splat"
        value={scan.splat_file_id}
        checked={checked}
        onChange={onToggle}
        className="size-5 shrink-0 accent-accent"
      />
      {scan.photo_id && (
        <PhotoImage
          photoId={scan.photo_id}
          className="aspect-video w-1/3 max-w-32 rounded-md bg-field object-cover"
        />
      )}
      <span className="wrap-anywhere grid min-w-20 flex-1 gap-1">
        {scan.scan_name}
        <span className="text-sm text-foreground/70">
          {scan.splat_file_name}
        </span>
      </span>
    </label>
  );
}
