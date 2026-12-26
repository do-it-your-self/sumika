import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ImagePlus } from "lucide-react";
import { type ChangeEvent, useState } from "react";
import { addPropertyImage, type PropertyDetail } from "../api";
import { listCompanyPropertiesQueryKey } from "../api/@tanstack/react-query.gen";
import { readReason } from "../property-documents/explain-failure";
import { chooseImages, IMAGE_TYPES } from "./choose-images";

/** 物件に画像を足すボタン。一度に何枚でも選べる。 */
export function AddImagesButton({ property }: { property: PropertyDetail }) {
  const queryClient = useQueryClient();
  const [refusals, setRefusals] = useState<string[]>([]);
  const [remaining, setRemaining] = useState(0);
  const adding = useMutation({
    mutationFn: async (files: File[]) => {
      // 選んだ順に並ぶように、1 枚ずつ送る
      for (const [index, file] of files.entries()) {
        setRemaining(files.length - index);
        await send(property.id, file);
      }
    },
    // 途中で失敗しても、送れた分は出す
    onSettled: () =>
      queryClient.invalidateQueries({
        queryKey: listCompanyPropertiesQueryKey(),
      }),
  });

  function choose({ currentTarget }: ChangeEvent<HTMLInputElement>) {
    const files = [...(currentTarget.files ?? [])];
    // 同じ画像を、もう一度選べるようにする
    currentTarget.value = "";
    if (files.length === 0) return;
    const { chosen, refusals } = chooseImages(files, property.image_ids.length);
    setRefusals(refusals);
    adding.reset();
    if (chosen.length > 0) adding.mutate(chosen);
  }

  const problems = [...refusals];
  if (adding.error) problems.push(adding.error.message);

  return (
    <div className="grid justify-items-end gap-2">
      {problems.length > 0 && (
        <div
          role="alert"
          className="wrap-anywhere rounded-2xl bg-panel px-4 py-2 text-alert text-sm"
        >
          {problems.map((problem) => (
            <p key={problem}>{problem}</p>
          ))}
        </div>
      )}
      <label className="flex cursor-pointer items-center rounded-full bg-panel px-4 text-sm leading-10 shadow-sm hover:bg-field has-disabled:cursor-default has-focus-visible:outline-2 has-focus-visible:outline-foreground">
        <ImagePlus aria-hidden="true" className="mr-2 size-5" />
        <span role="status">
          {adding.isPending && `追加しています（残り ${remaining}）`}
        </span>
        {!adding.isPending && "画像を追加"}
        <input
          type="file"
          multiple
          aria-label="画像を追加"
          accept={IMAGE_TYPES.join()}
          disabled={adding.isPending}
          onChange={choose}
          className="sr-only"
        />
      </label>
    </div>
  );
}

/** 送れなかったら、画面にそのまま出せる文で知らせる。 */
async function send(propertyId: number, file: File) {
  try {
    await addPropertyImage({
      path: { property_id: propertyId },
      body: { file },
      throwOnError: true,
    });
  } catch (error) {
    const reason =
      readReason(error) ?? "通信の状態を確かめて、もう一度選んでください";
    throw new Error(`「${file.name}」を追加できませんでした。${reason}`, {
      cause: error,
    });
  }
}
