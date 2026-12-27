import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, X } from "lucide-react";
import { useEffect, useId, useRef, useState } from "react";
import type { CategoryDetail } from "../api";
import {
  createCategoryMutation,
  listCategoriesOptions,
  listCategoriesQueryKey,
} from "../api/@tanstack/react-query.gen";
import {
  readReason,
  retryUnlessExplained,
} from "../property-documents/explain-failure";

interface CategoryDialogProps {
  chosen: CategoryDetail[];
  /** 付いていなければ付け、付いていれば外す */
  onToggle: (category: CategoryDetail) => void;
  onClose: () => void;
}

/** 物件に付けるカテゴリーを、会社のカテゴリーから選ぶダイアログ。無い言葉は、その場で作れる。 */
export function CategoryDialog({
  chosen,
  onToggle,
  onClose,
}: CategoryDialogProps) {
  const queryClient = useQueryClient();
  const dialogRef = useRef<HTMLDialogElement>(null);
  const searchRef = useRef<HTMLInputElement>(null);
  const titleId = useId();
  const [search, setSearch] = useState("");
  const categories = useQuery({
    ...listCategoriesOptions(),
    retry: retryUnlessExplained,
  });
  const mutationKey = ["createCategory"];
  const creation = useMutation({
    ...createCategoryMutation(),
    mutationKey,
    onSuccess: (created) => {
      queryClient.setQueryData<CategoryDetail[]>(
        listCategoriesQueryKey(),
        (known = []) => [...known, created],
      );
      onToggle(created);
      // 押したボタンは消える。続けて次の言葉を入れられるように、検索欄へ戻す
      searchRef.current?.select();
    },
    // ほかの画面で同じ名前を作っていたら、それを選べるように、一覧を読み直す
    onError: () =>
      queryClient.invalidateQueries({ queryKey: listCategoriesQueryKey() }),
  });

  useEffect(() => {
    dialogRef.current?.showModal();
    searchRef.current?.focus();
  }, []);

  const word = search.trim();
  const found = categories.data?.filter(({ name }) =>
    name.toLowerCase().includes(word.toLowerCase()),
  );
  const canCreate =
    word !== "" &&
    categories.isSuccess &&
    !categories.data.some(({ name }) => name === word);

  function create() {
    // ボタンが押せなくなる前に 2 回押されても、1 回だけ送る
    if (queryClient.isMutating({ mutationKey })) return;
    creation.mutate({ body: { name: word } });
  }

  let failure: string | undefined;
  if (categories.isError) {
    failure =
      readReason(categories.error) ??
      "カテゴリーを読み込めませんでした。通信の状態を確かめて、もう一度開いてください";
  }
  if (creation.isError) {
    failure =
      readReason(creation.error) ??
      "作れませんでした。通信の状態を確かめて、もう一度試してください";
  }

  return (
    <dialog
      ref={dialogRef}
      aria-labelledby={titleId}
      onClose={onClose}
      // 作っている間に閉じると、失敗しても気づけない
      onCancel={(event) => {
        if (creation.isPending) event.preventDefault();
      }}
      className="m-auto w-[min(32rem,calc(100%-2rem))] rounded-2xl bg-panel text-foreground backdrop:bg-black/40"
    >
      <div className="wrap-anywhere grid gap-4 p-6">
        <div className="flex items-center justify-between gap-4">
          <h2 id={titleId} className="font-bold text-lg">
            カテゴリーの追加
          </h2>
          <button
            type="button"
            aria-label="閉じる"
            disabled={creation.isPending}
            onClick={() => dialogRef.current?.close()}
            className="-mr-2 grid size-10 shrink-0 place-items-center rounded-full hover:bg-field disabled:opacity-60"
          >
            <X aria-hidden="true" className="size-5" />
          </button>
        </div>
        <input
          ref={searchRef}
          type="text"
          aria-label="カテゴリーを検索"
          placeholder="検索するか、新しい名前を入れる"
          value={search}
          readOnly={creation.isPending}
          onChange={(event) => {
            setSearch(event.target.value);
            creation.reset();
          }}
          className="w-full min-w-0 rounded-lg bg-field px-4 py-3"
        />
        {/* 絞り込んでも、ダイアログの大きさが変わらないようにする */}
        <div className="grid h-64 content-start gap-4 overflow-y-auto p-1">
          {failure && (
            <p role="alert" className="text-alert text-sm">
              {failure}
            </p>
          )}
          {found && found.length > 0 && (
            <ul className="flex flex-wrap gap-2">
              {found.map((category) => (
                <li key={category.id} className="min-w-0">
                  <button
                    type="button"
                    aria-pressed={chosen.some(({ id }) => id === category.id)}
                    onClick={() => onToggle(category)}
                    className="rounded-3xl bg-field px-4 py-2 text-left text-sm hover:bg-foreground/20 aria-pressed:bg-accent aria-pressed:text-background"
                  >
                    {category.name}
                  </button>
                </li>
              ))}
            </ul>
          )}
          {canCreate && (
            <button
              type="button"
              disabled={creation.isPending}
              onClick={create}
              className="flex items-center gap-1.5 justify-self-start rounded-3xl border border-line px-4 py-2 text-left text-sm hover:bg-field disabled:opacity-60"
            >
              <Plus aria-hidden="true" className="size-4 shrink-0" />
              <span>「{word}」を作る</span>
            </button>
          )}
        </div>
      </div>
    </dialog>
  );
}
