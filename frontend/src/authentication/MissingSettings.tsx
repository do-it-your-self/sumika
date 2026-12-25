interface MissingSettingsProps {
  names: string[];
}

/** ログインの設定が足りないことを、開発する人に知らせる画面。 */
export function MissingSettings({ names }: MissingSettingsProps) {
  return (
    <main className="grid min-h-dvh place-items-center p-4">
      <div className="grid w-full max-w-md gap-5 rounded-2xl bg-panel p-8">
        <h1 className="font-bold text-2xl">ログインの設定が足りません</h1>
        <p className="wrap-anywhere">
          <code>frontend/.env.development.local</code>{" "}
          に、次の値を書いてください。
        </p>
        <ul className="wrap-anywhere grid gap-2">
          {names.map((name) => (
            <li key={name}>
              <code>{name}</code>
            </li>
          ))}
        </ul>
        <p className="wrap-anywhere">
          書き方と値の調べ方は、<code>frontend/.env.example</code> にあります。
        </p>
      </div>
    </main>
  );
}
