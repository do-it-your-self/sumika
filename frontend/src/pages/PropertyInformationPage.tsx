import { useQuery } from "@tanstack/react-query";
import { useParams } from "react-router";
import { listCompanyPropertiesOptions } from "../api/@tanstack/react-query.gen";
import { InformationSection } from "../property-editing/InformationSection";

/** 不動産会社が、登録した物件の情報を確かめ、直す画面。読み込みと失敗は、親の CompanyPropertyPage が出す。 */
export function PropertyInformationPage() {
  const propertyId = Number(useParams().propertyId);
  const { data: properties } = useQuery(listCompanyPropertiesOptions());
  const property = properties?.find(({ id }) => id === propertyId);

  if (!property) return null;
  return <InformationSection key={propertyId} property={property} />;
}
