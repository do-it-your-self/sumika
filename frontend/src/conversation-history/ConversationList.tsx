import { NavLink } from "react-router";
import type { ConversationSummary } from "../api";
import { describeTime } from "../describe-time";
import { groupByProperty } from "../properties/group-by-property";

/** 物件ごとの会話の一覧。行を押すと、その会話を開く。読めない会話は、日時だけを出す。 */
export function ConversationList({
  conversations,
}: {
  conversations: ConversationSummary[];
}) {
  if (conversations.length === 0) return <p>会話はまだありません</p>;
  return (
    <div className="grid gap-8">
      {groupByProperty(conversations).map((group) => (
        <section key={group.propertyId} className="grid gap-3">
          <h2 className="wrap-anywhere font-bold">{group.propertyName}</h2>
          <ul className="grid gap-2">
            {group.items.map((conversation) => (
              <li key={conversation.id}>
                <ConversationRow conversation={conversation} />
              </li>
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
}

function ConversationRow({
  conversation,
}: {
  conversation: ConversationSummary;
}) {
  if (!conversation.first_question) {
    return (
      <div className="grid gap-1 rounded-lg px-4 py-3 text-sm text-foreground/70">
        <p>物件の掲載が終わったため、読めません</p>
        <p>{describeTime(conversation.started_at)}</p>
      </div>
    );
  }
  return (
    <NavLink
      to={`/conversations/${conversation.id}`}
      className="grid gap-1 rounded-lg border border-line bg-panel px-4 py-3 hover:border-accent aria-[current=page]:outline-2 aria-[current=page]:outline-accent"
    >
      <span className="truncate">{conversation.first_question}</span>
      <span className="text-sm text-foreground/70">
        {describeTime(conversation.started_at)}
      </span>
    </NavLink>
  );
}
