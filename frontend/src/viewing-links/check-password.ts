import {
  type ConversationDetail,
  getConversation,
  getOpenedViewingLink,
  listConversations,
} from "../api";
import { closeLink, openLink } from "./opened-link";

export interface OpenedLink {
  propertyId: number;
  /** この URL を開いた人が、前に残した会話 */
  savedConversation?: ConversationDetail;
}

/** パスワードを確かめて、内見を始めるために要るものを読む。違えば、API が返した理由を投げる。 */
export async function checkPassword(
  token: string,
  password: string,
): Promise<OpenedLink> {
  openLink(token, password);
  try {
    const { data: link } = await getOpenedViewingLink({ throwOnError: true });
    return {
      propertyId: link.property_id,
      savedConversation: await readSavedConversation(),
    };
  } catch (error) {
    closeLink();
    throw error;
  }
}

/** 1 つの URL に、会話は 1 つだけある。まだ質問していなければ無い。 */
async function readSavedConversation() {
  const { data: listed } = await listConversations({ throwOnError: true });
  if (listed.length === 0) return undefined;
  const { data: conversation } = await getConversation({
    path: { conversation_id: listed[0].id },
    throwOnError: true,
  });
  return conversation;
}
