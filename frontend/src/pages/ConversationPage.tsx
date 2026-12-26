import { useQuery } from "@tanstack/react-query";
import { Link, useParams } from "react-router";
import type { ConversationDetail } from "../api";
import { getConversationOptions } from "../api/@tanstack/react-query.gen";
import { BackLink } from "../back-arrow/BackArrow";
import { ConversationMessages } from "../conversation-history/ConversationMessages";
import { describeTime } from "../describe-time";
import { retryUnlessAnswered } from "../query-client";

/** 選んだ会話の、質問と答え。 */
export function ConversationPage() {
  const conversation = useQuery({
    ...getConversationOptions({
      path: { conversation_id: Number(useParams().conversationId) },
    }),
    retry: retryUnlessAnswered,
  });

  return (
    <div className="grid gap-4">
      {/* 広い画面では、履歴の一覧が横に出ている */}
      <BackLink
        to="/conversations"
        name="AIチャット履歴へ戻る"
        className="lg:hidden"
      />
      {conversation.isError && (
        <p role="alert" className="text-alert">
          {explainFailure(conversation.error.detail)}
        </p>
      )}
      {conversation.isSuccess && (
        <Conversation conversation={conversation.data} />
      )}
    </div>
  );
}

function Conversation({ conversation }: { conversation: ConversationDetail }) {
  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="grid min-w-0 gap-1">
          <h2 className="wrap-anywhere font-bold text-xl">
            {conversation.property_name}
          </h2>
          <p className="text-sm text-foreground/70">
            {describeTime(conversation.started_at)}
          </p>
        </div>
        <Link
          to={`/properties/${conversation.property_id}/viewing`}
          className="rounded-lg bg-accent px-5 py-3 font-bold text-background"
        >
          内見する
        </Link>
      </div>
      <ConversationMessages conversation={conversation} />
    </>
  );
}

/** reason は、API が返した理由。つながらなかったときや、サーバーの誤りのときは、文ではない。 */
function explainFailure(reason: unknown) {
  if (typeof reason === "string") return reason;
  return "会話を読み込めませんでした。時間をおいて、画面を読み込み直してください";
}
