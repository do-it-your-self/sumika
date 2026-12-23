import type { Plugin } from "vite";

/**
 * 「..」や「/.」の入ったパスを断り、公開していないファイルを指せないようにする。
 * ブラウザーは、これらをまとめてから送るので、ふつうの使い方では届かない。
 */
export function rejectRelativePaths(): Plugin {
  return {
    name: "reject-relative-paths",
    configureServer({ middlewares }) {
      middlewares.use((request, response, next) => {
        if (hasRelativePart(request.originalUrl ?? "/")) {
          response.statusCode = 403;
          response.end();
          return;
        }
        next();
      });
    },
  };
}

export function hasRelativePart(url: string): boolean {
  const path = decodeURIComponent(url.replace(/\?.*/, ""));
  const parts = path.split("/");
  return path.includes("\\") || parts.includes("..") || parts.includes(".");
}
