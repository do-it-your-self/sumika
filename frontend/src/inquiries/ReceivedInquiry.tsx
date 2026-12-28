import { useQueryClient } from "@tanstack/react-query";
import {
  type InquiryDetail,
  replyToInquiry,
  type ViewingLinkDetail,
} from "../api";
import { listInquiriesQueryKey } from "../api/@tanstack/react-query.gen";
import { describeTime } from "../describe-time";
import { linkAddress } from "../viewing-links/link-address";
import { InquiryForm } from "./InquiryForm";
import { InquiryMessages } from "./InquiryMessages";

interface ReceivedInquiryProps {
  propertyId: number;
  inquiry: InquiryDetail;
}

/** 会社に届いた 1 件の問い合わせ。だれからかと、やり取りを出し、返信を書ける。 */
export function ReceivedInquiry({ propertyId, inquiry }: ReceivedInquiryProps) {
  const queryClient = useQueryClient();
  const link = inquiry.viewing_link;
  const isDisabled = link !== null && link.disabled_at !== null;

  async function reply(body: string) {
    const { data: sent } = await replyToInquiry({
      path: { inquiry_id: inquiry.id },
      body: { body },
      throwOnError: true,
    });
    const queryKey = listInquiriesQueryKey({
      path: { property_id: propertyId },
    });
    // 送る前に始めた読み込みの結果で、送った返信が消えないようにする
    await queryClient.cancelQueries({ queryKey });
    queryClient.setQueryData<InquiryDetail[]>(queryKey, (inquiries) =>
      inquiries?.map((row) => {
        if (row.id !== inquiry.id) return row;
        const others = row.messages.filter(({ id }) => id !== sent.id);
        return { ...row, messages: [...others, sent] };
      }),
    );
    queryClient.invalidateQueries({ queryKey });
  }

  return (
    <>
      {link && <LinkSender link={link} />}
      {!link && <h4 className="font-bold">ログインした人</h4>}
      <InquiryMessages messages={inquiry.messages} reader="company" />
      {isDisabled && (
        <p className="text-foreground/70 text-sm">
          内見用の URL が無効なので、返信しても相手は読めません。
        </p>
      )}
      {!isDisabled && (
        <InquiryForm label="返信を書く" action="返信する" onSend={reply} />
      )}
    </>
  );
}

/** どの内見用の URL を開いた人か。「内見用の URL」の設定と見比べられるように、同じものを出す。 */
function LinkSender({ link }: { link: ViewingLinkDetail }) {
  return (
    <div className="grid gap-1">
      <h4 className="flex flex-wrap items-center gap-x-3 font-bold">
        内見用の URL を開いた人
        {link.disabled_at !== null && (
          <span className="rounded-full bg-field px-3 font-normal text-sm leading-7">
            無効
          </span>
        )}
      </h4>
      <p className="break-all font-mono text-sm">{linkAddress(link.token)}</p>
      <p className="text-foreground/70 text-sm">
        {describeTime(link.created_at)} に発行
      </p>
    </div>
  );
}
