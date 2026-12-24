import type { ConversationDetail } from "../api";
import { AnswerParagraph } from "../house-chat/Answer";
import { Question } from "../house-chat/Question";

type Message = ConversationDetail["messages"][number];

/** 質問と答えを、チャットで見たときと同じ形で並べる。 */
export function ConversationMessages({ messages }: { messages: Message[] }) {
  return (
    <div className="grid gap-6 rounded-2xl bg-panel p-4 text-sm/relaxed sm:p-6">
      {messages.map((message) => (
        <MessageBody key={message.id} message={message} />
      ))}
    </div>
  );
}

function MessageBody({ message }: { message: Message }) {
  if (message.role === "user") return <Question>{message.body}</Question>;
  return (
    <div className="grid gap-4">
      {message.paragraphs.map((paragraph, number) => (
        <AnswerParagraph
          // biome-ignore lint/suspicious/noArrayIndexKey: 残した答えの段落は、増えも減りもしない
          key={number}
          paragraph={{ ...paragraph, number }}
          isWriting={false}
        />
      ))}
    </div>
  );
}
