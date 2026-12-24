import type { ConversationDetail } from "../api";
import { AnswerParagraph } from "../house-chat/Answer";
import { objectsOf } from "../house-chat/objects-in-answer";
import { Question } from "../house-chat/Question";
import { ObjectLinks } from "./ObjectLinks";

type Message = ConversationDetail["messages"][number];

interface ConversationMessagesProps {
  propertyId: number;
  messages: Message[];
}

/** 質問と答えを、チャットで見たときと同じ形で並べる。 */
export function ConversationMessages({
  propertyId,
  messages,
}: ConversationMessagesProps) {
  return (
    <div className="grid gap-6 rounded-2xl bg-panel p-4 text-sm/relaxed sm:p-6">
      {messages.map((message) => (
        <MessageBody
          key={message.id}
          propertyId={propertyId}
          message={message}
        />
      ))}
    </div>
  );
}

interface MessageBodyProps {
  propertyId: number;
  message: Message;
}

function MessageBody({ propertyId, message }: MessageBodyProps) {
  if (message.role === "user") return <Question>{message.body}</Question>;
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
