import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router";
import { listCompanyPropertiesOptions } from "../api/@tanstack/react-query.gen";
import { PropertyList } from "../properties/PropertyList";
import { PropertyListFailure } from "../properties/PropertyListFailure";

/** 不動産会社が、自分の物件を見て、新しく登録するための画面。 */
export function CompanyPage() {
  const properties = useQuery(listCompanyPropertiesOptions());

  return (
    <div className="mx-auto grid max-w-5xl gap-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="font-bold text-2xl">物件</h1>
        <div className="flex flex-wrap items-center gap-6">
          <Link to="/viewing" className="leading-10 underline">
            家の中を歩く
          </Link>
          <Link
            to="/company/properties/new"
            className="rounded-lg bg-accent px-5 py-3 font-bold text-background"
          >
            物件を登録する
          </Link>
        </div>
      </div>
      {properties.isError && <PropertyListFailure />}
      {properties.isSuccess && (
        <PropertyList
          properties={properties.data}
          emptyMessage="登録した物件はまだありません"
        />
      )}
    </div>
  );
}
