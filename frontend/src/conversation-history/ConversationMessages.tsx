import type { ConversationDetail } from "../api";
import { CircledPlaces } from "../circling/CircledPlaces";
import { linkToQuestion } from "../circling/question-in-link";
import { AnswerParagraph } from "../house-chat/Answer";
import { objectsOf } from "../house-chat/objects-in-answer";
import { Question } from "../house-chat/Question";
import { ObjectLinks } from "./ObjectLinks";
import { SceneLink } from "./SceneLink";

type Message = ConversationDetail["messages"][number];

interface ConversationMessagesProps {
  conversation: ConversationDetail;
}

/** 質問と答えを、チャットで見たときと同じ形で並べる。 */
export function ConversationMessages({
  conversation,
}: ConversationMessagesProps) {
  return (
    <div className="grid gap-6 rounded-2xl bg-panel p-4 text-sm/relaxed sm:p-6">
      {conversation.messages.map((message) => (
        <MessageBody
          key={message.id}
          conversation={conversation}
          message={message}
        />
      ))}
    </div>
  );
}

interface MessageBodyProps {
  conversation: ConversationDetail;
  message: Message;
}

function MessageBody({ conversation, message }: MessageBodyProps) {
  const { id, property_id: propertyId } = conversation;
  if (message.role === "user") {
    return (
      <div className="grid justify-items-end gap-2">
        <Question>{message.body}</Question>
        {message.circled && <CircledPlaces places={message.circled} />}
        {message.viewpoint && (
          <SceneLink
            to={linkToQuestion(propertyId, id, message.viewpoint, message)}
          >
            質問した場所を 3D で見る
          </SceneLink>
        )}
      </div>
    );
  }
  const { paragraphs } = message;
  return (
    <div className="grid gap-4">
      {paragraphs.map((paragraph, number) => (
        <AnswerParagraph
          // biome-ignore lint/suspicious/noArrayIndexKey: 残した答えの段落は、増えも減りもしない
          key={number}
          paragraph={{ ...paragraph, number }}
          isWriting={false}
        />
      ))}
      <ObjectLinks
        propertyId={propertyId}
        objects={objectsOf(paragraphs.flatMap(({ bases }) => bases))}
      />
    </div>
  );
}
