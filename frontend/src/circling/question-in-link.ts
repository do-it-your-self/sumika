import { useQuery } from "@tanstack/react-query";
import type { CircledPlace, QuestionMessage } from "../api";
import { getConversationOptions } from "../api/@tanstack/react-query.gen";
import type { Viewpoint } from "../house-viewer/viewpoint";
import { linkToViewpoint } from "../viewing/viewpoint-in-link";

const CONVERSATION = "conversation";
const QUESTION = "question";

/** 質問した場所から内見を始めるリンク。画面を囲んだ質問なら、囲みも出る。 */
export function linkToQuestion(
  propertyId: number,
  conversationId: number,
  viewpoint: Viewpoint,
  { id, circled }: QuestionMessage,
): string {
  const link = linkToViewpoint(propertyId, viewpoint);
  if (!circled) return link;
  return `${link}&${CONVERSATION}=${conversationId}&${QUESTION}=${id}`;
}

/** 開いたリンクが指す質問の、囲んだ所。指していないか、読めなければ null。 */
export function usePlacesInLink(query: URLSearchParams): CircledPlace[] | null {
  const conversationId = Number(query.get(CONVERSATION));
  const { data: conversation } = useQuery({
    ...getConversationOptions({ path: { conversation_id: conversationId } }),
    enabled: conversationId > 0,
  });
  const questionId = Number(query.get(QUESTION));
  const message = conversation?.messages.find(({ id }) => id === questionId);
  if (message?.role !== "user") return null;
  return message.circled;
}
