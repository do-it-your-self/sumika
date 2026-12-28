import { useQuery } from "@tanstack/react-query";
import { useParams } from "react-router";
import {
  listCompanyPropertiesOptions,
  listViewingLinksOptions,
} from "../api/@tanstack/react-query.gen";
import { readReason } from "../property-documents/explain-failure";
import { retryUnlessAnswered } from "../query-client";
import { IssuedLinks } from "../viewing-links/IssuedLinks";
import { IssueLinkButton } from "../viewing-links/IssueLinkButton";

/** 不動産会社が、ログインなしで内見できる URL を発行し、無効にする画面。 */
export function ViewingLinksPage() {
  const propertyId = Number(useParams().propertyId);
  // 読み込みと失敗は、親の CompanyPropertyPage が出す
  const { data: properties } = useQuery(listCompanyPropertiesOptions());
  const property = properties?.find(({ id }) => id === propertyId);
  const links = useQuery({
    ...listViewingLinksOptions({ path: { property_id: propertyId } }),
    retry: retryUnlessAnswered,
  });

  if (!property) return null;
  if (links.isLoadingError) {
    return (
      <p role="alert" className="mx-auto max-w-5xl text-alert">
        {readReason(links.error) ??
          "発行した URL を読み込めませんでした。時間をおいて、画面を読み込み直してください"}
      </p>
    );
  }
  return (
    <div key={propertyId} className="mx-auto grid max-w-5xl gap-6">
      <h3 className="sr-only">内見用の URL</h3>
      <p className="text-foreground/70">
        URL
        を受け取った人は、パスワードを入力すると、ログインせずにこの物件を内見できます。同じ
        URL を開いた人は、同じメモとチャット、問い合わせを見ます。
      </p>
      {links.data && (
        <>
          <IssueLinkButton property={property} />
          <IssuedLinks propertyId={propertyId} links={links.data} />
        </>
      )}
    </div>
  );
}
