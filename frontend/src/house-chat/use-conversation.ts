import { useInfiniteQuery } from "@tanstack/react-query";
import { type RefObject, useEffect, useMemo, useRef, useState } from "react";
import {
  type ChatMessagePage,
  type ChatQuestion,
  listChatMessages,
} from "../api";
import { listChatMessagesInfiniteQueryKey } from "../api/@tanstack/react-query.gen";
import type { Viewpoint } from "../house-viewer/viewpoint";
import { retryUnlessAnswered } from "../query-client";
import {
  type Exchange,
  receiveEvent,
  restoreExchanges,
  startExchange,
} from "./conversation";
import { streamAnswer } from "./stream-answer";

export interface Conversation {
  exchanges: Exchange[];
  isAnswering: boolean;
  ask: (question: string) => void;
  /** 答えを待つのをやめ、次の質問を送れるようにする */
  stop: () => void;
  /** 最後の質問の答えが最後まで届かなかったときに、同じ質問をもう一度送る */
  askAgain: () => void;
  earlier: EarlierMessages;
}

/** 前に残した質問と答えの、読み込みの様子。 */
export interface EarlierMessages {
  /** 最初の読み込みの途中 */
  isPending: boolean;
  isFailed: boolean;
  /** 読み込んだ区切りの数。増えたら、一覧の上に足されている */
  pageCount: number;
  hasMore: boolean;
  load: () => void;
}

/** 家についての質問と答え。前に残したものは、新しいほうから区切って読む。 */
export function useConversation(
  propertyId: number,
  viewpointRef: RefObject<Viewpoint>,
): Conversation {
  const saved = useSavedMessages(propertyId);
  // この画面を開いてから送った質問
  const [asked, setAsked] = useState<Exchange[]>([]);
  const answeringRef = useRef<AbortController | null>(null);

  // 画面を離れたら、答えの残りを受け取らない
  useEffect(() => () => answeringRef.current?.abort(), []);

  async function send(before: Exchange[], question: string) {
    // 続けて 2 回押されても、1 回だけ送る
    if (answeringRef.current) return;
    const answering = new AbortController();
    answeringRef.current = answering;

    // 残っているものの ID は正なので、重ならないように負にする
    let exchange = startExchange(-before.length - 1, question);
    setAsked([...before, exchange]);
    const body: ChatQuestion = { question, viewpoint: viewpointRef.current };
    for await (const event of streamAnswer(
      propertyId,
      body,
      answering.signal,
    )) {
      // 止めたあとに届いたものは、書き足さない
      if (answering.signal.aborted) return;
      exchange = receiveEvent(exchange, event);
      setAsked([...before, exchange]);
    }
    answeringRef.current = null;
  }

  const last = asked.at(-1);
  // 中身が変わったときだけ、別の配列にする。一覧を下まで送るかを、これで決める
  const exchanges = useMemo(
    () => [...saved.exchanges, ...asked],
    [saved.exchanges, asked],
  );

  function stop() {
    if (!answeringRef.current || !last) return;
    answeringRef.current.abort();
    answeringRef.current = null;
    setAsked([
      ...asked.slice(0, -1),
      { ...last, progress: { type: "stopped" } },
    ]);
  }

  return {
    exchanges,
    isAnswering: last?.progress.type === "answering",
    ask: (question) => send(asked, question),
    stop,
    askAgain: () => {
      if (last?.question) send(asked.slice(0, -1), last.question);
    },
    earlier: saved.earlier,
  };
}

const NO_EXCHANGES: Exchange[] = [];

function useSavedMessages(propertyId: number) {
  const options = { path: { property_id: propertyId } };
  const query = useInfiniteQuery({
    queryKey: listChatMessagesInfiniteQueryKey(options),
    queryFn: async ({ pageParam, signal }) => {
      const { data } = await listChatMessages({
        ...options,
        query: { before: pageParam },
        signal,
        throwOnError: true,
      });
      return data;
    },
    initialPageParam: undefined as number | undefined,
    getNextPageParam: oldestIdOf,
    // 開いている間は読み直さない。読み直すと、この画面で送った質問が 2 つ並ぶ
    staleTime: Number.POSITIVE_INFINITY,
    // 開き直したときは、新しいほうから読み直す
    gcTime: 0,
    retry: retryUnlessAnswered,
  });
  const pages = query.data?.pages;
  const exchanges = useMemo(() => {
    if (!pages) return NO_EXCHANGES;
    // 区切りは新しい順、区切りの中は古い順に並んでいる
    return restoreExchanges(
      pages.toReversed().flatMap((page) => page.messages),
    );
  }, [pages]);
  return {
    exchanges,
    earlier: {
      isPending: query.isPending,
      isFailed: query.isLoadingError || query.isFetchNextPageError,
      pageCount: pages?.length ?? 0,
      hasMore: query.hasNextPage,
      load: () => {
        if (query.isFetching) return;
        if (query.isLoadingError) query.refetch();
        else query.fetchNextPage();
      },
    },
  };
}

/** この区切りより前を読むときに指す ID。前が無ければ undefined。 */
function oldestIdOf({ has_earlier, messages }: ChatMessagePage) {
  if (!has_earlier) return undefined;
  return messages[0].id;
}
