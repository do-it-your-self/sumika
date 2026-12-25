const REQUIRED = ["VITE_COGNITO_USER_POOL_ID", "VITE_COGNITO_WEB_CLIENT_ID"];

/** ログインに要るのに、値が無い設定の名前。ビルドした画面では、内部の名前を見せないように、いつも空にする。 */
export function findMissingSettings(): string[] {
  if (!import.meta.env.DEV) return [];
  return REQUIRED.filter((name) => !import.meta.env[name]);
}
