import type { ConversationSummary } from "../api";

export interface PropertyConversations {
  propertyId: number;
  propertyName: string;
  conversations: ConversationSummary[];
}

/** 新しい順の会話を、物件ごとに分ける。物件は、最後に会話を始めた順に並ぶ。 */
export function groupByProperty(
  conversations: ConversationSummary[],
): PropertyConversations[] {
  const groups = new Map<number, PropertyConversations>();
  for (const conversation of conversations) {
    const group = groups.get(conversation.property_id) ?? {
      propertyId: conversation.property_id,
      propertyName: conversation.property_name,
      conversations: [],
    };
    group.conversations.push(conversation);
    groups.set(group.propertyId, group);
  }
  return [...groups.values()];
}
