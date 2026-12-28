/** 内見用の URL。公開のアドレスを設定していなければ、いま開いているアドレスで作る。 */
export function linkAddress(token: string) {
  const site = import.meta.env.VITE_PUBLIC_SITE_URL || window.location.origin;
  return `${site.replace(/\/+$/, "")}/viewings/${token}`;
}
