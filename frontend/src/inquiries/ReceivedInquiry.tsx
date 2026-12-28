import { useQueryClient } from "@tanstack/react-query";
import {
  type InquiryDetail,
  replyToInquiry,
  type ViewingLinkDetail,
} from "../api";
import { listInquiriesQueryKey } from "../api/@tanstack/react-query.gen";
import { describeTime } from "../describe-time";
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

  let sender = "ログインした人";
  if (link) sender = describeLink(link);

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
      <div className="grid gap-1">
        <h4 className="flex flex-wrap items-center gap-x-3 font-bold">
          問い合わせ {inquiry.id}
          {isDisabled && (
            <span className="rounded-full bg-field px-3 font-normal text-sm leading-7">
              無効
            </span>
          )}
        </h4>
        <p className="text-foreground/70 text-sm">{sender}</p>
      </div>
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

/** どの内見用の URL か。アドレスは長いので、「内見用の URL」の設定と見比べられる分だけを出す。 */
function describeLink(link: ViewingLinkDetail) {
  return `${describeTime(link.created_at)} に発行した内見用の URL（末尾 ${link.token.slice(-6)}）を開いた人`;
}
