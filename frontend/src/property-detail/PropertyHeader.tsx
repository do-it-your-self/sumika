import { type ReactNode, useEffect, useState } from "react";
import { Link } from "react-router";
import type { PropertyDetail } from "../api";
import { CategoryBadges } from "../properties/CategoryBadges";
import { DealTypeBadge } from "../properties/DealTypeBadge";
import { describePrice } from "../properties/describe-property";
import { AddImagesButton } from "../property-images/AddImagesButton";
import { DeleteImageButton } from "../property-images/DeleteImageButton";
import { ImageDialog } from "../property-images/ImageDialog";
import { LargeImage } from "../property-images/LargeImage";
import { NoImage } from "../property-images/NoImage";
import { returnTo } from "../viewing/place-to-return";

interface PropertyHeaderProps {
  property: PropertyDetail;
  /** この詳細画面の URL。内見から、ここへ戻る */
  address: string;
  /** 画像を足したり消したりできるか */
  canEditImages?: boolean;
}

/** 物件の詳細画面の上の方。画像、物件の情報、内見への入り口を、縦に並べる。 */
export function PropertyHeader({
  property,
  address,
  canEditImages = false,
}: PropertyHeaderProps) {
  // 一覧を下まで送ってから開いても、画面の上から見せる
  useEffect(() => {
    // scrollTo は Promise を返すことがある。そのまま返すと、後始末の関数として呼ばれてしまう
    window.scrollTo(0, 0);
  }, []);

  return (
    <>
      <HeaderImage property={property} canEdit={canEditImages} />
      <div className="wrap-anywhere mx-auto grid w-full max-w-5xl gap-1">
        <div className="flex flex-wrap items-baseline justify-between gap-x-6">
          <h1 className="font-bold text-2xl">{property.name}</h1>
          <p className="flex flex-wrap items-baseline gap-x-2 font-bold text-accent text-xl">
            <DealTypeBadge dealType={property.deal_type} />
            <span>{describePrice(property)}</span>
          </p>
        </div>
        <p className="text-foreground/70">{property.address}</p>
        <p className="flex flex-wrap gap-x-4 text-foreground/70">
          <span>{property.layout}</span>
          <span>{property.floor_area_m2} ㎡</span>
        </p>
        <CategoryBadges categories={property.categories} />
        <Link
          to={`/properties/${property.id}/viewing`}
          state={returnTo(address)}
          className="mt-4 rounded-lg bg-accent px-10 py-3 text-center font-bold text-background sm:justify-self-start"
        >
          内見する
        </Link>
      </div>
    </>
  );
}

interface HeaderImageProps {
  property: PropertyDetail;
  canEdit: boolean;
}

/** 1 枚目の画像を、HomeLayout の余白を打ち消して、左右いっぱいに出す。押すと、大きく見られる。 */
function HeaderImage({ property, canEdit }: HeaderImageProps) {
  const { name, image_ids } = property;
  const [isOpen, setIsOpen] = useState(false);
  // 最後の 1 枚を消したら閉じる。閉じておかないと、次に足したときに、また開いてしまう
  if (isOpen && image_ids.length === 0) setIsOpen(false);

  let renderDelete: ((imageId: number) => ReactNode) | undefined;
  if (canEdit) {
    renderDelete = (imageId) => (
      <DeleteImageButton key={imageId} imageId={imageId} />
    );
  }

  return (
    <div className="relative -mx-4 -mt-4 grid h-56 place-content-center overflow-hidden bg-line/40 sm:-mx-6 sm:-mt-6 sm:h-80">
      {image_ids.length === 0 && <NoImage />}
      {image_ids.length > 0 && (
        <button
          type="button"
          aria-label="画像を大きく見る"
          onClick={() => setIsOpen(true)}
          className="absolute inset-0 grid cursor-zoom-in place-content-center focus-visible:outline-2 focus-visible:-outline-offset-4"
        >
          <LargeImage
            key={image_ids[0]}
            id={image_ids[0]}
            className="absolute inset-0 size-full object-cover"
          />
        </button>
      )}
      {image_ids.length > 1 && (
        <p className="pointer-events-none absolute bottom-3 left-4 rounded-full bg-panel px-4 text-sm leading-10 shadow-sm sm:left-6">
          全 {image_ids.length} 枚
        </p>
      )}
      {canEdit && (
        <div className="absolute right-4 bottom-3 max-w-[calc(100%-2rem)] sm:right-6">
          <AddImagesButton property={property} />
        </div>
      )}
      {isOpen && (
        <ImageDialog
          name={name}
          imageIds={image_ids}
          onClose={() => setIsOpen(false)}
          renderDelete={renderDelete}
        />
      )}
    </div>
  );
}
