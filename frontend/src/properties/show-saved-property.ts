import type { QueryClient } from "@tanstack/react-query";
import type { PropertyDetail } from "../api";
import {
  listCompanyPropertiesQueryKey,
  listListedPropertiesQueryKey,
} from "../api/@tanstack/react-query.gen";

/** 会社が変えた物件を、読み直さずに画面へ出す。 */
export function showSavedProperty(
  queryClient: QueryClient,
  saved: PropertyDetail,
) {
  queryClient.setQueryData<PropertyDetail[]>(
    listCompanyPropertiesQueryKey(),
    (properties) => properties?.map((row) => replaceSame(row, saved)),
  );
  // 非公開にした物件や、直す前の情報が、一瞬でも見えないように、覚えている物件一覧を捨てる
  queryClient.removeQueries({ queryKey: listListedPropertiesQueryKey() });
}

function replaceSame(row: PropertyDetail, saved: PropertyDetail) {
  if (row.id === saved.id) return saved;
  return row;
}
