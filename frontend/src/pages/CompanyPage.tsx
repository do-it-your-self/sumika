import { useQuery } from "@tanstack/react-query";
import {
  getCurrentCompanyOptions,
  listCompanyPropertiesOptions,
} from "../api/@tanstack/react-query.gen";
import { skipsLogin } from "../authentication/development-login";
import { NewPropertyLink } from "../properties/NewPropertyLink";
import { PropertyRowFrames } from "../properties/PropertyFrames";
import { PropertyList } from "../properties/PropertyList";
import { PropertyListFailure } from "../properties/PropertyListFailure";

/** 不動産会社が、自分の物件を見て、設定を開くための画面。 */
export function CompanyPage() {
  // 会社は、外の CompanyLayout が確かめたもの
  const { data: company } = useQuery(getCurrentCompanyOptions());
  const properties = useQuery(listCompanyPropertiesOptions());

  return (
    <div className="grid gap-6">
      <div className="grid gap-1">
        <h1 className="font-bold text-2xl">物件の管理</h1>
        {/* ログインを飛ばしているときの会社は、開発用の仮のもの */}
        {!skipsLogin() && (
          <p className="wrap-anywhere text-foreground/70">{company?.name}</p>
        )}
      </div>
      {properties.isPending && <PropertyRowFrames />}
      {properties.isError && (
        <>
          <PropertyListFailure />
          <NewPropertyLink />
        </>
      )}
      {properties.isSuccess && <PropertyList properties={properties.data} />}
    </div>
  );
}
