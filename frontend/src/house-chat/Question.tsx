import { SentTime } from "./SentTime";

interface QuestionProps {
  askedAt?: string;
  children: string;
}

/** 利用者が送った質問。 */
export function Question({ askedAt, children }: QuestionProps) {
  return (
    <div className="ml-10 grid justify-items-end gap-1">
      {askedAt && <SentTime time={askedAt} />}
      <p className="wrap-anywhere whitespace-pre-wrap rounded-2xl bg-field px-3.5 py-2">
        {children}
      </p>
    </div>
  );
}
