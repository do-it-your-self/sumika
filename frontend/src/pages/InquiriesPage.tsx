import { useQuery } from "@tanstack/react-query";
import { useParams } from "react-router";
import { listInquiriesOptions } from "../api/@tanstack/react-query.gen";
import { ReceivedInquiry } from "../inquiries/ReceivedInquiry";
import { readReason } from "../property-documents/explain-failure";
import { retryUnlessAnswered } from "../query-client";

/** 不動産会社の担当者が、物件に届いた問い合わせを読んで、返信する画面。 */
export function InquiriesPage() {
  const propertyId = Number(useParams().propertyId);
  const inquiries = useQuery({
    ...listInquiriesOptions({ path: { property_id: propertyId } }),
    retry: retryUnlessAnswered,
  });

  return (
    <div className="mx-auto max-w-5xl">
      <h3 className="sr-only">問い合わせ</h3>
      {inquiries.isLoadingError && (
        <p role="alert" className="text-alert">
          {readReason(inquiries.error) ??
            "問い合わせを読み込めませんでした。時間をおいて、画面を読み込み直してください"}
        </p>
      )}
      {inquiries.data?.length === 0 && (
        <p className="text-foreground/70">まだ問い合わせはありません。</p>
      )}
      {inquiries.data && inquiries.data.length > 0 && (
        <ul aria-label="届いた問い合わせ" className="grid gap-4">
          {inquiries.data.map((inquiry) => (
            <li
              key={inquiry.id}
              className="grid gap-5 rounded-2xl bg-panel p-5"
            >
              <ReceivedInquiry propertyId={propertyId} inquiry={inquiry} />
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
