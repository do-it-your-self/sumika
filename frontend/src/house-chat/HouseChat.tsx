import { History, MessageCircle, Minus } from "lucide-react";
import { type RefObject, useState } from "react";
import { createPortal } from "react-dom";
import { Link } from "react-router";
import type { ConversationDetail, DocumentPage } from "../api";
import type { Viewpoint } from "../house-viewer/viewpoint";
import { InquirySwitch } from "../inquiries/InquirySwitch";
import {
  CollapsedHeader,
  HEADER_BUTTON,
  PanelTitle,
} from "../viewing/panel-header";
import { ToolButton } from "../viewing/ToolButton";
import { ChatPanel } from "./ChatPanel";
import { SourcePage } from "./SourcePage";
import { useConversation } from "./use-conversation";

interface HouseChatProps {
  propertyId: number;
  /** 内見用の URL から開いている */
  isVisitor?: boolean;
  /** 続ける会話。無ければ、新しく始める */
  savedConversation?: ConversationDetail;
  /** 今の視点。質問と一緒に残す */
  viewpointRef: RefObject<Viewpoint>;
  /** 答えに出てきた物を選んだとき */
  onVisitObject: (objectId: number) => void;
  /** 開閉のボタンを置く所（ツールバーの中） */
  buttonPlace: HTMLElement | null;
  /** 道具のパネル（メモのノートなど）が、同じ列に出ている */
  hasToolPanel: boolean;
  /** パネルと両方を開いているときに、チャットの方を広げる */
  isFront: boolean;
  onFrontChange: (isFront: boolean) => void;
}

/**
 * 家について質問するチャット。家の表示に重ねて置く。
 * たたんだ状態で始まる。たたんでいる間も、会話は残り、答えの続きも届く。
 */
export function HouseChat({
  propertyId,
  isVisitor = false,
  savedConversation,
  viewpointRef,
  onVisitObject,
  buttonPlace,
  hasToolPanel,
  isFront,
  onFrontChange,
}: HouseChatProps) {
  const conversation = useConversation(
    propertyId,
    viewpointRef,
    savedConversation,
  );
  const [isOpen, setIsOpen] = useState(false);
  const [isInquiring, setIsInquiring] = useState(false);
  const [openPage, setOpenPage] = useState<DocumentPage>();
  const [inquiryPlace, setInquiryPlace] = useState<HTMLElement | null>(null);

  function open() {
    setIsOpen(true);
    onFrontChange(true);
  }
  function close() {
    setIsOpen(false);
    onFrontChange(false);
  }
  // パネルの下で見出しだけになっている間は、ボタンを押しても閉じずに広げる
  const isCollapsed = hasToolPanel && !isFront;
  function toggle() {
    if (isOpen && !isCollapsed) close();
    else open();
  }

  function visitObject(objectId: number) {
    if (coversHouse()) close();
    onVisitObject(objectId);
  }

  // パネルがある列では、残りの高さを使う。開くときは高さ 0 から伸びて、パネルに被さる
  let height =
    "min-h-72 flex-1 portrait:mt-auto portrait:h-[45dvh] portrait:flex-none short:h-full short:min-h-0 short:flex-none";
  if (hasToolPanel) height = "min-h-0 grow basis-0 starting:grow-0";
  if (isCollapsed) height = "min-h-14 grow-0 basis-0";
  // 高さが変わる間は、中身を縮めずに下を切る。縮めると、入力欄の所にスクロールバーがちらつく
  let bodyHeight = "min-h-0 motion-safe:animate-hold";
  if (isCollapsed) bodyHeight = "min-h-80";

  return (
    <>
      <section
        id="house-chat"
        aria-label="チャット"
        hidden={!isOpen}
        data-open={isOpen || undefined}
        className={`pointer-events-auto flex w-88 max-w-full flex-col overflow-hidden rounded-2xl bg-panel shadow-md text-sm motion-safe:animate-emerge motion-safe:transition-[flex-grow,min-height] motion-safe:duration-150 ${height}`}
      >
        {isCollapsed && (
          <CollapsedHeader
            icon={MessageCircle}
            name="チャット"
            onExpand={() => onFrontChange(true)}
          />
        )}
        <div hidden={isCollapsed} className="flex items-center p-1.5">
          <PanelTitle icon={MessageCircle} name="チャット" />
          {/* 内見用の URL から開いた人には、過去の会話の画面が無い */}
          {!isVisitor && (
            <Link
              to="/conversations"
              aria-label="過去の会話"
              title="過去の会話"
              className={HEADER_BUTTON}
            >
              <History aria-hidden="true" className="size-5" />
            </Link>
          )}
          {/* 担当者への問い合わせのボタンは、InquirySwitch が描く */}
          <div ref={setInquiryPlace} />
          <button
            type="button"
            aria-label="チャットをたたむ"
            title="チャットをたたむ"
            onClick={close}
            className={`ml-auto ${HEADER_BUTTON}`}
          >
            <Minus aria-hidden="true" className="size-5" />
          </button>
        </div>
        {/* 見出しだけにするときは、枠が縮み終えるまで、中身を残す */}
        <div
          hidden={isCollapsed}
          className={`flex-1 motion-safe:transition-[display] motion-safe:transition-discrete motion-safe:duration-150 ${bodyHeight}`}
        >
          <InquirySwitch
            propertyId={propertyId}
            isVisitor={isVisitor}
            isInquiring={isInquiring}
            onSwitch={setIsInquiring}
            buttonPlace={inquiryPlace}
          >
            <ChatPanel
              conversation={conversation}
              onVisitObject={visitObject}
              onOpenPage={setOpenPage}
            />
          </InquirySwitch>
        </div>
      </section>
      {buttonPlace &&
        createPortal(
          <ToolButton
            icon={MessageCircle}
            label="チャット"
            aria-pressed={isOpen}
            onClick={toggle}
          />,
          buttonPlace,
        )}
      {openPage && (
        <SourcePage page={openPage} onClose={() => setOpenPage(undefined)} />
      )}
    </>
  );
}

/** 開いたチャットが、家の表示の真ん中まで覆う。 */
function coversHouse() {
  return !window.matchMedia("(orientation: landscape) and (min-height: 30rem)")
    .matches;
}
