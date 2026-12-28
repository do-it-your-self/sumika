import type { ViewingLinkDetail } from "../api";
import { describeTime } from "../describe-time";
import { CopyButton } from "./CopyButton";
import { DisableLinkButton } from "./DisableLinkButton";
import { linkAddress } from "./link-address";

interface IssuedLinksProps {
  propertyId: number;
  links: ViewingLinkDetail[];
}

/** 発行した内見用の URL とパスワード。新しい順に並べる。 */
export function IssuedLinks({ propertyId, links }: IssuedLinksProps) {
  if (links.length === 0) return null;
  return (
    <ul aria-label="発行した URL" className="grid gap-4">
      {links.map((link) => (
        <li key={link.id} className="grid gap-3 rounded-2xl bg-panel p-5">
          <IssuedLink propertyId={propertyId} link={link} />
        </li>
      ))}
    </ul>
  );
}

interface IssuedLinkProps {
  propertyId: number;
  link: ViewingLinkDetail;
}

function IssuedLink({ propertyId, link }: IssuedLinkProps) {
  const address = linkAddress(link.token);
  const issuedAt = `${describeTime(link.created_at)} に発行`;

  if (link.disabled_at !== null) {
    return (
      <>
        <p className="break-all font-mono text-foreground/60 text-sm">
          {address}
        </p>
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2 text-sm">
          <span className="rounded-full bg-field px-3 leading-7">無効</span>
          <span className="text-foreground/70">{issuedAt}</span>
        </div>
      </>
    );
  }
  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 sm:flex-nowrap">
        <p className="min-w-0 break-all font-mono text-sm">{address}</p>
        <CopyButton name="URL をコピー" text={address} />
      </div>
      <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2">
        <p>
          パスワード
          <span className="ml-3 font-bold font-mono text-lg">
            {link.password}
          </span>
        </p>
        <CopyButton name="パスワードをコピー" text={link.password} />
      </div>
      <div className="flex flex-wrap items-center justify-between gap-x-6 text-sm">
        <span className="text-foreground/70">{issuedAt}</span>
        <DisableLinkButton propertyId={propertyId} link={link} />
      </div>
    </>
  );
}
