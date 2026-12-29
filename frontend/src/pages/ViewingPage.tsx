import { useQuery } from "@tanstack/react-query";
import { ArrowLeft } from "lucide-react";
import {
  lazy,
  type MouseEvent,
  Suspense,
  useCallback,
  useMemo,
  useRef,
  useState,
} from "react";
import { createPortal } from "react-dom";
import { Link, useParams, useSearchParams } from "react-router";
import type { CircledPlace, ConversationDetail, ViewingDetail } from "../api";
import { getViewingOptions } from "../api/@tanstack/react-query.gen";
import { AskedPlaces } from "../circling/AskedPlaces";
import { CirclingLayer } from "../circling/CirclingLayer";
import { usePlacesInLink } from "../circling/question-in-link";
import { ErrorBoundary } from "../ErrorBoundary";
import { HouseChat } from "../house-chat/HouseChat";
import {
  atEyeHeight,
  DEFAULT_EYE_HEIGHT,
  raise,
} from "../house-viewer/eye-height";
import { HouseLoading } from "../house-viewer/HouseLoading";
import { LoadFailure } from "../house-viewer/LoadFailure";
import type { Viewpoint } from "../house-viewer/viewpoint";
import { ImageEditLayer } from "../image-editing/ImageEditLayer";
import { useLookSensitivity } from "../look-sensitivity/use-look-sensitivity";
import { MemoLayer } from "../memos/MemoLayer";
import { MemoListDialog } from "../memos/MemoListDialog";
import { useObjectInLink } from "../object-visit/object-in-link";
import { useObjectVisit } from "../object-visit/use-object-visit";
import { retryUnlessAnswered } from "../query-client";
import { HouseMap } from "../rooms/HouseMap";
import { fetchSplat } from "../viewing/fetch-splat";
import { usePlaceToReturn } from "../viewing/place-to-return";
import { ViewingMenu } from "../viewing/ViewingMenu";
import { type ViewingTool, ViewingToolbar } from "../viewing/ViewingToolbar";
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
  const propertyId = Number(useParams().propertyId);
  // メモの一覧からほかの物件へ移ったら、視点や道具の状態を作り直す
  return <Viewing key={propertyId} propertyId={propertyId} />;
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
      {isLoading && !viewing.isLoadingError && <HouseLoading />}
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
  // 書いているメモの、もとの囲み。書いていない間は無い
  const [memoPlace, setMemoPlace] = useState<CircledPlace>();
  // 札を押して開いたメモ
  const [openedMemoId, setOpenedMemoId] = useState<number>();
  const [hasUnsavedMemo, setHasUnsavedMemo] = useState(false);
  // 画面を止めて、ペンで囲める間は true
  const [isCircling, setIsCircling] = useState(false);
  const [isEditingImage, setIsEditingImage] = useState(false);
  const [isListingMemos, setIsListingMemos] = useState(false);
  const [mapPlace, setMapPlace] = useState<HTMLElement | null>(null);
  const [chatButtonPlace, setChatButtonPlace] = useState<HTMLElement | null>(
    null,
  );
  const [notePlace, setNotePlace] = useState<HTMLElement | null>(null);
  // 道具のパネル（メモのノートか、壁紙・家具）とチャットは、右の列に積む。両方を開いているときは、片方だけを広げる
  const [isChatFront, setIsChatFront] = useState(false);
  const [isNoteWide, setIsNoteWide] = useState(false);
  const hasNote = memoPlace !== undefined || openedMemoId !== undefined;
  const hasToolPanel = hasNote || isEditingImage;
  let tool: ViewingTool | undefined;
  if (hasNote || isCircling) tool = "pen";
  if (isEditingImage) tool = "image";
  const isHeld = tool !== undefined;

  function changeEyeHeight(next: number) {
    viewpointRef.current = raise(viewpointRef.current, next - eyeHeight);
    setEyeHeight(next);
  }

  function canDiscardUnsaved() {
    // 打ったばかりの分は、ノートを閉じるときに残る。残せなかった分があるときだけ聞く
    return !hasUnsavedMemo || window.confirm("残せていない分は消えます。");
  }

  /** 道具を替える。残せていない分を消さないと答えられたら、替えずに false を返す */
  function changeTool(next?: ViewingTool) {
    if (!canDiscardUnsaved()) return false;
    forgetNote();
    setIsCircling(next === "pen");
    setIsEditingImage(next === "image");
    // あとから開いた方を広げる
    if (next === "image") setIsChatFront(false);
    return true;
  }

  /** 残せていない分を聞かずに、ノートを閉じる */
  function forgetNote() {
    setHasUnsavedMemo(false);
    setMemoPlace(undefined);
    setOpenedMemoId(undefined);
  }

  function openMemo(memoId: number) {
    setOpenedMemoId(memoId);
    // あとから開いた方を広げる
    setIsChatFront(false);
    setIsNoteWide(false);
  }

  function writeMemo(place: CircledPlace) {
    setIsCircling(false);
    setMemoPlace(place);
    // あとから開いた方を広げる。チャットは、下で見出しだけになる
    setIsChatFront(false);
    setIsNoteWide(false);
  }

  function showMemoPlace(
    event: MouseEvent,
    memoPropertyId: number,
    viewpoint: Viewpoint,
  ) {
    // ほかの物件のメモは、リンクのまま、その物件の内見へ移る
    if (memoPropertyId !== propertyId) {
      if (!canDiscardUnsaved()) event.preventDefault();
      return;
    }
    // 同じ家は、読み込み直さずに、書いた視点へ移る
    event.preventDefault();
    if (!changeTool()) return;
    setIsListingMemos(false);
    goTo(viewpoint);
  }

  function visitObject(objectId: number) {
    // 画面を止めたままだと、移れない
    if (isEditingImage) {
      if (!canDiscardUnsaved()) return;
      setHasUnsavedMemo(false);
      setIsEditingImage(false);
    }
    setIsCircling(false);
    visit(objectId);
  }

  // 右の列（地図、道具のパネル、チャット）の左右と下の端
  let columnEdges = "right-4 bottom-24 portrait:left-4 xl:bottom-4";
  // 囲んでいる間は、ツールバーの上に案内を出すので、重ならないように、その上で止める。
  // 壁紙・家具は、囲んだ後にパネルが動かないように、使っている間ずっと、その上で止める
  if (isCircling || isEditingImage) {
    columnEdges = "right-4 bottom-36 portrait:left-4 xl:bottom-4";
  }
  // 広げたノートとチャットは、左上の「戻る」の右から始める。
  // 下の中央を通るので、どの幅でもツールバーの上で止める
  if (hasNote && isNoteWide) {
    columnEdges =
      "right-4 bottom-24 left-38 [&_#house-chat]:w-full [&_#memo-note]:w-full";
  }

  return (
    // スマートフォンの幅では、スティックを、下の中央のツールバーより上に置く
    <div className="relative h-full max-sm:[--stick-bottom:6rem] portrait:has-[#house-chat[data-open]]:[--stick-bottom:calc(45dvh+7rem)]">
      <ErrorBoundary fallback={<LoadFailure />}>
        <Suspense fallback={<HouseLoading />}>
          <HouseViewer
            fetchSplat={fetchHouse}
            start={start}
            maxSplats={MAX_SPLATS[quality]}
            viewpointRef={viewpointRef}
            eyeHeight={eyeHeight}
            lookSensitivity={lookSensitivity}
            destination={destination}
            isHeld={isHeld || isListingMemos}
          >
            {(scene, isSwitching) => (
              <>
                {isCircling && (
                  <CirclingLayer
                    scanKey={viewing.scan_key}
                    scene={scene}
                    onWriteMemo={writeMemo}
                  />
                )}
                {linked && askedPlaces && !isHeld && (
                  <AskedPlaces
                    scene={scene}
                    viewpoint={linked}
                    places={askedPlaces}
                  />
                )}
                {isEditingImage && (
                  <ImageEditLayer
                    propertyId={propertyId}
                    scene={scene}
                    onUnsavedChange={setHasUnsavedMemo}
                    panel={{
                      place: notePlace,
                      isCollapsed: isChatFront,
                      onExpand: () => setIsChatFront(false),
                    }}
                  />
                )}
                {!isCircling && !isEditingImage && (
                  <MemoLayer
                    propertyId={propertyId}
                    scene={scene}
                    circled={memoPlace}
                    openedId={openedMemoId}
                    onOpen={openMemo}
                    onClose={() => changeTool()}
                    onDeleted={forgetNote}
                    onUnsavedChange={setHasUnsavedMemo}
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
        chosen={tool}
        onChoose={changeTool}
        onOpenMemos={() => setIsListingMemos(true)}
        chatPlaceRef={setChatButtonPlace}
      />
      {isListingMemos && (
        <MemoListDialog
          onClose={() => setIsListingMemos(false)}
          onShowPlace={showMemoPlace}
        />
      )}
      <PropertyBar name={viewing.property_name} isVisitor={isVisitor} />
      {isFailed && (
        <p
          role="alert"
          className="absolute inset-x-4 top-40 portrait:top-56 z-20 mx-auto w-fit rounded-lg bg-panel shadow-md px-4 py-2 text-alert text-sm"
        >
          この物の場所へ移れませんでした。
        </p>
      )}
      {/* 右上のメニューの下に、地図、道具のパネル、チャットを並べる。
          道具のパネルを出している間は、メニューを隠すので、上の端から使う。
          下は、幅が足りなければ、ツールバーの上で止める。
          資料のページは、メニューのボタンも覆う */}
      <div
        className={`pointer-events-none absolute top-28 z-10 flex flex-col items-end gap-2 has-[[data-tool-panel]]:top-4 has-[#source-page]:z-30 portrait:top-40 lg:landscape:top-16 short:top-4 short:flex-row-reverse short:items-start short:has-[[data-tool-panel]]:flex-col short:has-[[data-tool-panel]]:items-end ${columnEdges}`}
      >
        <div
          ref={setMapPlace}
          data-held={isHeld || undefined}
          data-tool={hasToolPanel || undefined}
          // 囲んでいる間は、消すとチャットの大きさが変わるので、場所を残す。
          // 道具のパネルを出している間は、場所もパネルに譲る
          className="flex min-h-0 flex-col data-held:invisible data-tool:hidden portrait:max-h-[calc(100dvh-19rem)] short:mt-24 short:h-[calc(100%-6rem)] short:min-w-40 short:items-end"
        />
        <div ref={setNotePlace} className="contents" />
        <HouseChat
          propertyId={propertyId}
          isVisitor={isVisitor}
          savedConversation={savedConversation}
          viewpointRef={viewpointRef}
          onVisitObject={visitObject}
          buttonPlace={chatButtonPlace}
          hasToolPanel={hasToolPanel}
          isFront={isChatFront}
          onFrontChange={setIsChatFront}
        />
      </div>
    </div>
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
