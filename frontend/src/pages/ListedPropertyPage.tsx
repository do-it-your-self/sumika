import { useQuery } from "@tanstack/react-query";
import { useParams } from "react-router";
import { listListedPropertiesOptions } from "../api/@tanstack/react-query.gen";
import { PropertyListFailure } from "../properties/PropertyListFailure";
import { PropertyDetailFrame } from "../property-detail/PropertyDetailFrame";
import { PropertyHeader } from "../property-detail/PropertyHeader";
import { PropertyOverviewSection } from "../property-overview/PropertyOverviewSection";

/** 物件一覧から開く、掲載中の物件の詳細画面。 */
export function ListedPropertyPage() {
  const propertyId = Number(useParams().propertyId);
  const properties = useQuery(listListedPropertiesOptions());

  if (properties.isPending) return <PropertyDetailFrame />;
  if (!properties.data) return <PropertyListFailure />;
  const property = properties.data.find(({ id }) => id === propertyId);
  if (!property) {
    return (
      <p role="alert">この物件は、掲載が終わったか、まだ公開されていません</p>
    );
  }
  return (
    <div className="grid gap-6">
      <PropertyHeader
        property={property}
        address={`/properties/${propertyId}`}
      />
      <PropertyOverviewSection property={property} />
    </div>
  );
}
