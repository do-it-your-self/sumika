/** 物件の一覧を読み込めなかったときの知らせ。 */
export function PropertyListFailure() {
  return (
    <p role="alert" className="text-red-300">
      物件を読み込めませんでした。時間をおいて、画面を読み込み直してください
    </p>
  );
}
