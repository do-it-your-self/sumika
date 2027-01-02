import { useQuery } from "@tanstack/react-query";
import { writeSecurityNoteTexts } from "../api";
import { listSecurityNotesOptions } from "../api/@tanstack/react-query.gen";
import { retryUnlessAnswered } from "../query-client";

/** 防犯の指摘があるか。窓やドアの高さの値が無ければ、指摘は 1 つも無い。 */
export function useHasSecurityNotes(propertyId: number) {
  const { data } = useQuery({
    ...listSecurityNotesOptions({ path: { property_id: propertyId } }),
    retry: retryUnlessAnswered,
  });
  return data !== undefined && data.notes.length > 0;
}

/** 物件の防犯の指摘。まだ文の無い指摘があれば、文を書いてもらい、書けたら差し替える。 */
export function useSecurityNotes(propertyId: number) {
  const path = { property_id: propertyId };
  const measured = useQuery({
    ...listSecurityNotesOptions({ path }),
    retry: retryUnlessAnswered,
  });
  const lacksText =
    measured.data?.notes.some(({ text }) => text === null) ?? false;
  const written = useQuery({
    // 値が変わったら、書き直してもらう
    queryKey: ["writeSecurityNoteTexts", propertyId, measured.data],
    queryFn: async () => {
      const { data } = await writeSecurityNoteTexts({
        path,
        throwOnError: true,
      });
      return data;
    },
    enabled: lacksText,
    // 書くたびに費用がかかるので、自動では頼み直さない
    retry: false,
    staleTime: Number.POSITIVE_INFINITY,
  });

  return {
    data: written.data ?? measured.data,
    error: measured.error,
    isWriting: written.isFetching,
    isWritingFailed: written.isError,
  };
}
