import { useQuery } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { Link } from "react-router";
import type { PlanCandidate } from "../api";
import {
  getPlanCandidatePagesOptions,
  getPlanCandidateThumbnailOptions,
} from "../api/@tanstack/react-query.gen";
import { BlobImage } from "../photos/BlobImage";
import { useSeen } from "../photos/use-seen";
import { readReason } from "../property-documents/explain-failure";
import { retryUnlessAnswered } from "../query-client";
import { isSamePage, type PlanPage, togglePage } from "./plan-choice";
import { StepButtons } from "./StepButtons";

const PDF = "application/pdf";

interface ChoosePlansStepProps {
  propertyId: number;
  candidates: PlanCandidate[];
  /** 家の階数。この数まで選べる */
  floorCount: number;
  /** 選んだ順。最初が 1 階 */
  chosen: PlanPage[];
  onChange: (chosen: PlanPage[]) => void;
  onBack: () => void;
  onNext: () => void;
}

/** 資料の画像と PDF のページを並べ、低い階から順に、間取り図を選ぶ。 */
export function ChoosePlansStep({
  propertyId,
  candidates,
  floorCount,
  chosen,
  onChange,
  onBack,
  onNext,
}: ChoosePlansStepProps) {
  function tilesOf(file: PlanCandidate, pageCount: number) {
    return Array.from({ length: pageCount }, (_, index) => {
      const page = { fileId: file.file_id, pageNumber: index + 1 };
      const floors = chosen.flatMap((row, order) => {
        if (isSamePage(row, page)) return [order + 1];
        return [];
      });
      let name = file.original_name;
      if (file.content_type === PDF) name += ` ${page.pageNumber} ページ`;
      return (
        <PlanTile
          key={page.pageNumber}
          propertyId={propertyId}
          page={page}
          name={name}
          floors={floors}
          disabled={floors.length === 0 && chosen.length >= floorCount}
          onToggle={() => onChange(togglePage(chosen, page))}
        />
      );
    });
  }

  return (
    <div className="grid gap-4">
      {candidates.length === 0 && (
        <p>
          物件の資料に、画像も PDF もありません。
          <Link
            to={`/company/properties/${propertyId}/documents`}
            className="underline"
          >
            資料に間取り図を足す
          </Link>
        </p>
      )}
      {candidates.length > 0 && (
        <>
          <p>
            {describeChoice(floorCount)}
            選んだ図は、内見する人にも見えます
          </p>
          <ul className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4">
            {candidates.map((file) => {
              if (file.content_type !== PDF) return tilesOf(file, 1);
              return (
                <PdfPages
                  key={file.file_id}
                  propertyId={propertyId}
                  file={file}
                >
                  {(pageCount) => tilesOf(file, pageCount)}
                </PdfPages>
              );
            })}
          </ul>
        </>
      )}
      {/* 画像が多くても、一番下まで送らずに進めるようにする */}
      <div className="sticky bottom-0 -mx-1 bg-background px-1 py-3">
        <StepButtons onBack={onBack} next="次へ" onNext={onNext} />
      </div>
    </div>
  );
}

function describeChoice(floorCount: number) {
  if (floorCount === 1) return "間取り図を 1 枚選んでください。";
  return `1 階の間取り図から順に、${floorCount} 枚まで選んでください。`;
}

interface PdfPagesProps {
  propertyId: number;
  file: PlanCandidate;
  children: (pageCount: number) => ReactNode;
}

/** PDF のページの数を調べて、1 枚ずつ並べる。 */
function PdfPages({ propertyId, file, children }: PdfPagesProps) {
  const pages = useQuery({
    ...getPlanCandidatePagesOptions({
      path: { property_id: propertyId, file_id: file.file_id },
    }),
    // 添えたファイルの中身は、あとから変わらない
    staleTime: Number.POSITIVE_INFINITY,
    retry: retryUnlessAnswered,
  });
  if (pages.data) return children(pages.data.page_count);
  return (
    <li className="min-w-0">
      <div className="grid aspect-4/3 place-content-center rounded-lg bg-field p-4 text-sm">
        {pages.isError && <p role="alert">{describeFailure(pages.error)}</p>}
      </div>
      <p title={file.original_name} className="mt-1.5 truncate text-sm">
        {file.original_name}
      </p>
    </li>
  );
}

interface PlanTileProps {
  propertyId: number;
  page: PlanPage;
  name: string;
  /** この図を選んである階。選んでいなければ空 */
  floors: number[];
  disabled: boolean;
  onToggle: () => void;
}

function PlanTile({
  propertyId,
  page,
  name,
  floors,
  disabled,
  onToggle,
}: PlanTileProps) {
  const { ref, seen } = useSeen<HTMLLIElement>();
  const image = useQuery({
    ...getPlanCandidateThumbnailOptions({
      path: { property_id: propertyId, file_id: page.fileId },
      query: { page: page.pageNumber },
    }),
    enabled: seen,
    staleTime: Number.POSITIVE_INFINITY,
    retry: retryUnlessAnswered,
  });
  const isChosen = floors.length > 0;
  const order = floors.join(", ");
  let label = name;
  if (isChosen) label = `${name}（${order} 階）`;

  return (
    <li ref={ref} className="min-w-0">
      <button
        type="button"
        aria-label={label}
        aria-pressed={isChosen}
        disabled={disabled}
        onClick={onToggle}
        className="group block w-full text-left disabled:opacity-50"
      >
        <span className="relative grid aspect-4/3 place-content-center overflow-hidden rounded-lg bg-field text-sm outline-accent group-aria-pressed:outline-3">
          {image.isError && (
            <span className="p-4">{describeFailure(image.error)}</span>
          )}
          {image.data && (
            <BlobImage
              image={image.data}
              // 間取り図かどうかを見分けられるように、切り取らずに全体を見せる
              className="absolute inset-0 size-full bg-white object-contain"
            />
          )}
          <span className="absolute top-2 right-2 grid h-8 min-w-8 place-content-center rounded-full border-2 border-ink/40 bg-white/80 px-1 font-bold text-background group-aria-pressed:border-accent group-aria-pressed:bg-accent">
            {order}
          </span>
        </span>
        <span title={name} className="mt-1.5 block truncate text-sm">
          {name}
        </span>
      </button>
    </li>
  );
}

function describeFailure(error: unknown) {
  return readReason(error) ?? "画像を読み込めませんでした";
}
