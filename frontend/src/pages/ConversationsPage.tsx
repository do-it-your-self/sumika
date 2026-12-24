import { useQuery } from "@tanstack/react-query";
import { Link, Outlet, useParams } from "react-router";
import { listConversationsOptions } from "../api/@tanstack/react-query.gen";
import { firstPageOf } from "../authentication/first-page";
import { loggedInUserOptions } from "../authentication/logged-in-user";
import { ConversationList } from "../conversation-history/ConversationList";

/** 自分の会話を、物件ごとの一覧から選んで読み返す画面。狭いときは、一覧か会話の片方だけを出す。 */
export function ConversationsPage() {
  const { conversationId } = useParams();
  const conversations = useQuery(listConversationsOptions());
  const { data: user } = useQuery(loggedInUserOptions);

  return (
    <main className="mx-auto grid max-w-6xl content-start gap-8 p-4 sm:p-8 lg:grid-cols-[20rem_1fr]">
      <div
        data-chosen={conversationId !== undefined}
        className="grid min-w-0 content-start gap-6 data-[chosen=true]:max-lg:hidden"
      >
        <div>
          {user && (
            <Link to={firstPageOf(user)} className="leading-10 underline">
              物件の一覧へ戻る
            </Link>
          )}
          <h1 className="font-bold text-2xl">会話の履歴</h1>
        </div>
        {conversations.isLoadingError && (
          <p role="alert" className="text-red-300">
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
    </main>
  );
}
