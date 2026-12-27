import { useQuery } from "@tanstack/react-query";
import { Outlet, useParams } from "react-router";
import { listConversationsOptions } from "../api/@tanstack/react-query.gen";
import { ConversationList } from "../conversation-history/ConversationList";

/** 自分の会話を、物件ごとの一覧から選んで読み返す画面。狭いときは、一覧か会話の片方だけを出す。 */
export function ConversationsPage() {
  const { conversationId } = useParams();
  const conversations = useQuery(listConversationsOptions());

  return (
    <div className="grid max-w-6xl gap-8 lg:grid-cols-[16rem_1fr] xl:grid-cols-[20rem_1fr]">
      <div
        data-chosen={conversationId !== undefined}
        className="grid min-w-0 content-start gap-6 data-[chosen=true]:max-lg:hidden"
      >
        <h1 className="font-bold text-2xl">AIチャット履歴</h1>
        {conversations.isLoadingError && (
          <p role="alert" className="text-alert">
            会話を読み込めませんでした。時間をおいて、画面を読み込み直してください
          </p>
        )}
        {conversations.data && (
          <ConversationList conversations={conversations.data} />
        )}
      </div>
      <div className="min-w-0">
        <Outlet />
      </div>
    </div>
  );
}
