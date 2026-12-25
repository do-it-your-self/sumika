import { useQuery } from "@tanstack/react-query";
import { listCompanyPropertiesOptions } from "../api/@tanstack/react-query.gen";

/** どの物件の資料かを示す、物件の名前。 */
export function PropertyName({ propertyId }: { propertyId: number }) {
  const properties = useQuery(listCompanyPropertiesOptions());

  return (
    // 名前が出たときに下が動かないように、いつも 1 行分の場所を取る
    <p className="wrap-anywhere min-h-6 text-foreground/70">
      {properties.data?.find(({ id }) => id === propertyId)?.name}
    </p>
  );
}
