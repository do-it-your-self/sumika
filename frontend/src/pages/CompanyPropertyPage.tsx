import { useQuery } from "@tanstack/react-query";
import { useParams } from "react-router";
import { listCompanyPropertiesOptions } from "../api/@tanstack/react-query.gen";
import { PropertyListFailure } from "../properties/PropertyListFailure";
import { PropertyDetailFrame } from "../property-detail/PropertyDetailFrame";
import { PropertyHeader } from "../property-detail/PropertyHeader";
import { PropertySettings } from "../property-settings/PropertySettings";

/** 物件の管理から開く、会社の物件の詳細画面。画像を足したり消したりでき、下に設定が付く。 */
export function CompanyPropertyPage() {
  const propertyId = Number(useParams().propertyId);
  const properties = useQuery(listCompanyPropertiesOptions());

  if (properties.isPending) return <PropertyDetailFrame />;
  if (!properties.data) return <PropertyListFailure />;
  const property = properties.data.find(({ id }) => id === propertyId);
  if (!property) return <p role="alert">物件が見つかりません</p>;
  const address = `/company/properties/${propertyId}`;
  return (
    <div className="grid gap-6">
      <PropertyHeader property={property} address={address} canEditImages />
      <PropertySettings address={address} />
    </div>
  );
}
