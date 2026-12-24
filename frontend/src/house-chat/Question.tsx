/** 利用者が送った質問。 */
export function Question({ children }: { children: string }) {
  return (
    <p className="wrap-anywhere ml-10 justify-self-end whitespace-pre-wrap rounded-2xl bg-field px-3.5 py-2">
      {children}
    </p>
  );
}
