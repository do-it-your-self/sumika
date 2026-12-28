import { useQuery } from "@tanstack/react-query";
import { ArrowLeft } from "lucide-react";
import { lazy, Suspense, useCallback, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Link, useParams, useSearchParams } from "react-router";
import type { CircledPlace, ConversationDetail, ViewingDetail } from "../api";
import { getViewingOptions } from "../api/@tanstack/react-query.gen";
import { AskedPlaces } from "../circling/AskedPlaces";
import { CirclingLayer } from "../circling/CirclingLayer";
import { PlaceDragging } from "../circling/PlaceDragging";
import { usePlacesInLink } from "../circling/question-in-link";
import { useCircling } from "../circling/use-circling";
import { ErrorBoundary } from "../ErrorBoundary";
import type { Stroke } from "../handwriting/strokes";
import { HouseChat } from "../house-chat/HouseChat";
import {
  atEyeHeight,
  DEFAULT_EYE_HEIGHT,
  raise,
} from "../house-viewer/eye-height";
import { LoadFailure } from "../house-viewer/LoadFailure";
import { LoadProgress } from "../house-viewer/LoadProgress";
import { useLookSensitivity } from "../look-sensitivity/use-look-sensitivity";
import { MemoLayer } from "../memos/MemoLayer";
import { useObjectInLink } from "../object-visit/object-in-link";
import { useObjectVisit } from "../object-visit/use-object-visit";
import { retryUnlessAnswered } from "../query-client";
import { HouseMap } from "../rooms/HouseMap";
import { fetchSplat } from "../viewing/fetch-splat";
import { usePlaceToReturn } from "../viewing/place-to-return";
import { ViewingMenu } from "../viewing/ViewingMenu";
import { ViewingToolbar } from "../viewing/ViewingToolbar";
import { viewpointInLink } from "../viewing/viewpoint-in-link";
import {
  DEFAULT_QUALITY,
  MAX_SPLATS,
  type ViewingQuality,
} from "../viewing-quality/quality";
import {
  useChooseQuality,
  useViewingQuality,
} from "../viewing-quality/use-viewing-quality";

// 3D を描く部品は大きいので、内見の画面を開くときに読み込む
const HouseViewer = lazy(() => import("../house-viewer/HouseViewer"));

/** ログインした人が、選んだ物件の、家の中を歩く画面。 */
export function ViewingPage() {
  return <Viewing propertyId={Number(useParams().propertyId)} />;
}

interface ViewingProps {
  propertyId: number;
  /** 内見用の URL から開いている。ほかの画面へのリンクを出さない */
  isVisitor?: boolean;
  /** チャットで続ける会話。無ければ、新しく始める */
  savedConversation?: ConversationDetail;
}

/** 物件の、家の中を歩く画面の中身。 */
export function Viewing({
  propertyId,
  isVisitor = false,
  savedConversation,
}: ViewingProps) {
  const viewing = useQuery({
    ...getViewingOptions({ path: { property_id: propertyId } }),
    retry: retryUnlessAnswered,
  });
  const quality = useViewingQuality();
  const isLoading = viewing.isPending || quality.isPending;

  return (
    // data-light は、明るい画面の印（index.css と index.html）
    <main data-light className="relative h-dvh overflow-hidden text-foreground">
      {isLoading && !viewing.isLoadingError && <LoadProgress />}
      {viewing.isLoadingError && (
        <ViewingFailure reason={viewing.error.detail} />
      )}
      {viewing.data && !quality.isPending && (
        <House
          propertyId={propertyId}
          isVisitor={isVisitor}
          savedConversation={savedConversation}
          viewing={viewing.data}
          // 読めなくても、内見はできるようにする
          savedQuality={quality.data ?? DEFAULT_QUALITY}
        />
      )}
      {!viewing.data && !isVisitor && <PropertyBar isVisitor={false} />}
    </main>
  );
}

interface HouseProps {
  propertyId: number;
  isVisitor: boolean;
  savedConversation?: ConversationDetail;
  viewing: ViewingDetail;
  savedQuality: ViewingQuality;
}

function House({
  propertyId,
  isVisitor,
  savedConversation,
  viewing,
  savedQuality,
}: HouseProps) {
  // 保存できなくても、この内見では、選んだ品質で描く
  const [quality, setQuality] = useState(savedQuality);
  const choose = useChooseQuality();
  // 開いている間は同じ関数を渡し続ける。作り直した関数を渡すと、家も読み直される
  const fetchHouse = useCallback(
    (signal: AbortSignal) => fetchSplat(propertyId, signal),
    [propertyId],
  );
  const [query] = useSearchParams();
  const [linked] = useState(() => viewpointInLink(query));
  const askedPlaces = usePlacesInLink(query);
  // 別の値を渡すと、家が読み直されるので、目の高さを変えても作り直さない
  const start = useMemo(
    () => atEyeHeight(viewing.start, DEFAULT_EYE_HEIGHT),
    [viewing.start],
  );
  const viewpointRef = useRef(linked ?? start);
  const [eyeHeight, setEyeHeight] = useState(DEFAULT_EYE_HEIGHT);
  const [lookSensitivity, chooseLookSensitivity] = useLookSensitivity();
  const { destination, isFailed, visit, goTo } = useObjectVisit();
  useObjectInLink(visit);
  // 書いているメモの、最初の線。書いていない間は無い
  const [firstStrokes, setFirstStrokes] = useState<Stroke[]>();
  // 書いているメモの、もとの囲み。囲まずに書くときは無い
  const [memoPlace, setMemoPlace] = useState<CircledPlace>();
  const [hasUnsavedMemo, setHasUnsavedMemo] = useState(false);
  const circling = useCircling();
  const [mapPlace, setMapPlace] = useState<HTMLElement | null>(null);
  const [chatButtonPlace, setChatButtonPlace] = useState<HTMLElement | null>(
    null,
  );
  const [notePlace, setNotePlace] = useState<HTMLElement | null>(null);
  // メモのノートとチャットは、右の列に積む。両方を開いているときは、片方だけを広げる
  const [isChatFront, setIsChatFront] = useState(false);
  const [isNoteWide, setIsNoteWide] = useState(false);
  const hasNote = firstStrokes !== undefined;
  const isHeld = firstStrokes !== undefined || circling.isActive;

  function changeEyeHeight(next: number) {
    viewpointRef.current = raise(viewpointRef.current, next - eyeHeight);
    setEyeHeight(next);
  }

  function changePen(isPenChosen: boolean) {
    if (isPenChosen === isHeld) return;
    // 打ったばかりの分は、ノートを閉じるときに残る。残せなかった分があるときだけ聞く
    if (hasUnsavedMemo && !window.confirm("残せていない分は消えます。")) return;
    setHasUnsavedMemo(false);
    setFirstStrokes(undefined);
    if (isPenChosen) circling.start();
    else circling.finish();
  }

  function writeMemo(strokes: Stroke[], place?: CircledPlace) {
    circling.finish();
    setFirstStrokes(strokes);
    setMemoPlace(place);
    // あとから開いた方を広げる。チャットは、下で見出しだけになる
    setIsChatFront(false);
    setIsNoteWide(false);
  }

  function endMemo(isWritten: boolean) {
    setHasUnsavedMemo(false);
    setFirstStrokes(undefined);
    // 何も書かずに閉じたら、書き始める前の、囲む画面に戻す
    if (!isWritten) circling.start();
  }

  function visitObject(objectId: number) {
    // 画面を止めたままだと、移れない
    circling.finish();
    visit(objectId);
  }

  // 右の列（地図、メモのノート、チャット）の左右と下の端
  let columnEdges = "right-4 bottom-24 portrait:left-4 xl:bottom-4";
  // 広げたノートとチャットは、左上の「戻る」の右から始める。
  // 下の中央を通るので、どの幅でもツールバーの上で止める
  if (hasNote && isNoteWide) {
    columnEdges =
      "right-4 bottom-24 left-38 [&_#house-chat]:w-full [&_#memo-note]:w-full";
  }

  return (
    <PlaceDragging onDrop={circling.quote}>
      {/* スマートフォンの幅では、スティックを、下の中央のツールバーより上に置く */}
      <div className="relative h-full max-sm:[--stick-bottom:6rem] portrait:has-[#house-chat[data-open]]:[--stick-bottom:calc(45dvh+7rem)]">
        <ErrorBoundary fallback={<LoadFailure />}>
          <Suspense fallback={<LoadProgress />}>
            <HouseViewer
              fetchSplat={fetchHouse}
              start={start}
              maxSplats={MAX_SPLATS[quality]}
              viewpointRef={viewpointRef}
              eyeHeight={eyeHeight}
              lookSensitivity={lookSensitivity}
              destination={destination}
              isHeld={isHeld}
            >
              {(scene, isSwitching) => (
                <>
                  {circling.isActive && (
                    <CirclingLayer
                      scanKey={viewing.scan_key}
                      scene={scene}
                      circling={circling}
                      onWriteMemo={(place) => {
                        if (place) writeMemo([place.line], place);
                        else writeMemo([]);
                      }}
                    />
                  )}
                  {linked && askedPlaces && !isHeld && (
                    <AskedPlaces
                      scene={scene}
                      viewpoint={linked}
                      places={askedPlaces}
                    />
                  )}
                  {!circling.isActive && (
                    <MemoLayer
                      propertyId={propertyId}
                      scene={scene}
                      firstStrokes={firstStrokes}
                      circled={memoPlace}
                      onUnsavedChange={setHasUnsavedMemo}
                      onWritingEnd={endMemo}
                      panel={{
                        place: notePlace,
                        isCollapsed: isChatFront,
                        isWide: isNoteWide,
                        onExpand: () => setIsChatFront(false),
                        onToggleWide: () => setIsNoteWide(!isNoteWide),
                      }}
                    />
                  )}
                  {mapPlace &&
                    createPortal(
                      <HouseMap
                        propertyId={propertyId}
                        scene={scene}
                        onEnterRoom={(viewpoint) =>
                          goTo(atEyeHeight(viewpoint, eyeHeight))
                        }
                      />,
                      mapPlace,
                    )}
                  <div hidden={isHeld}>
                    <ViewingMenu
                      eyeHeight={eyeHeight}
                      onEyeHeightChange={changeEyeHeight}
                      lookSensitivity={lookSensitivity}
                      onLookSensitivityChange={chooseLookSensitivity}
                      quality={quality}
                      onQualityChange={(next) => {
                        setQuality(next);
                        choose.mutate(next);
                      }}
                      isSwitching={isSwitching}
                      isSaveFailed={choose.isError}
                    />
                  </div>
                </>
              )}
            </HouseViewer>
          </Suspense>
        </ErrorBoundary>
        {/* 家を読み込んでいる間も、チャットを開けるように、家の表示の外に置く */}
        <ViewingToolbar
          isPenChosen={isHeld}
          onPenChange={changePen}
          chatPlaceRef={setChatButtonPlace}
        />
        <PropertyBar name={viewing.property_name} isVisitor={isVisitor} />
        {isFailed && (
          <p
            role="alert"
            className="absolute inset-x-4 top-40 portrait:top-56 z-20 mx-auto w-fit rounded-lg bg-panel shadow-md px-4 py-2 text-alert text-sm"
          >
            この物の場所へ移れませんでした。
          </p>
        )}
        {/* 右上のメニューの下に、地図、メモのノート、チャットを並べる。
          ノートを出している間は、メニューを隠すので、上の端から使う。
          下は、幅が足りなければ、ツールバーの上で止める。
          資料のページは、メニューのボタンも覆う */}
        <div
          className={`pointer-events-none absolute top-28 z-10 flex flex-col items-end gap-2 has-[#memo-note]:top-4 has-[#source-page]:z-30 portrait:top-40 lg:landscape:top-16 short:top-4 short:flex-row-reverse short:items-start short:has-[#memo-note]:flex-col short:has-[#memo-note]:items-end ${columnEdges}`}
        >
          <div
            ref={setMapPlace}
            data-held={isHeld || undefined}
            data-note={hasNote || undefined}
            // 囲んでいる間は、消すとチャットの大きさが変わるので、場所を残す。
            // ノートを出している間は、場所もノートに譲る
            className="flex min-h-0 flex-col data-held:invisible data-note:hidden portrait:max-h-[calc(100dvh-19rem)] short:mt-24 short:h-[calc(100%-6rem)] short:min-w-40 short:items-end"
          />
          <div ref={setNotePlace} className="contents" />
          <HouseChat
            propertyId={propertyId}
            isVisitor={isVisitor}
            savedConversation={savedConversation}
            viewpointRef={viewpointRef}
            circling={circling}
            onVisitObject={visitObject}
            buttonPlace={chatButtonPlace}
            hasNote={hasNote}
            isFront={isChatFront}
            onFrontChange={setIsChatFront}
          />
        </div>
      </div>
    </PlaceDragging>
  );
}

/** reason は、API が返した理由。つながらなかったときや、サーバーの誤りのときは、文ではない。 */
function ViewingFailure({ reason }: { reason: unknown }) {
  if (typeof reason !== "string") return <LoadFailure />;
  return (
    <p
      role="alert"
      className="absolute inset-0 grid place-content-center p-8 text-center"
    >
      {reason}
    </p>
  );
}

interface PropertyBarProps {
  name?: string;
  isVisitor: boolean;
}

/** 見ている物件の名前と、開いた画面に戻るボタン。内見用の URL から開いた人には、戻る画面が無い。 */
function PropertyBar({ name, isVisitor }: PropertyBarProps) {
  const placeToReturn = usePlaceToReturn();
  return (
    <div className="absolute top-4 left-4 flex max-w-[calc(100%-5rem)] flex-col items-start gap-2 text-sm">
      {!isVisitor && (
        <div className="rounded-full bg-panel shadow-md p-1">
          <Link
            to={placeToReturn.path}
            className="flex items-center gap-1.5 rounded-full bg-field px-3 leading-8 hover:bg-foreground/20"
          >
            <ArrowLeft aria-hidden="true" className="size-4" />
            {placeToReturn.name}
          </Link>
        </div>
      )}
      {name && (
        <h1 className="max-w-full truncate rounded-full bg-panel shadow-md px-4 font-bold leading-10">
          {name}
        </h1>
      )}
    </div>
  );
}
