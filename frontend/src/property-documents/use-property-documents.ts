import { useQuery } from "@tanstack/react-query";
import { useParams } from "react-router";
import { listPropertyDocumentsOptions } from "../api/@tanstack/react-query.gen";
import { readReason, retryUnlessExplained } from "./explain-failure";

/** 画面の URL にある物件の、資料の一覧。 */
export function usePropertyDocuments() {
  const propertyId = Number(useParams().propertyId);
  const { data, error } = useQuery({
    ...listPropertyDocumentsOptions({ path: { property_id: propertyId } }),
    retry: retryUnlessExplained,
  });

  let failure: string | undefined;
  if (error && !data) {
    failure =
      readReason(error) ??
      "資料を読み込めませんでした。時間をおいて、画面を読み込み直してください";
  }
  return { propertyId, documents: data, failure };
}
