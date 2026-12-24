import { normalizePath, type Plugin } from "vite";

/** Vite が画面を動かすために足す部品 */
const VITE_PARTS = ["/@vite/client", "/@vite/env", "/@react-refresh"];

/** 上のフォルダーを指す「..」や、読む側によって意味の変わる文字を含む名前 */
const UNCLEAR_NAME = /\.\.|\/\/|[. ](\/|$)|[\\%?#:*"<>|\p{C}]/u;

/** Vite が付けるクエリは、この文字だけでできている */
const PLAIN_QUERY = /^[\w&=.-]*$/;

/**
 * 公開する場所（server.fs.allow）の中を指すと言い切れるリクエストだけを、Vite に渡す。
 * URL の読み方は何通りもあるので、Vite がどう読んでも、ほかのファイルに届かないようにする。
 */
export function serveAllowedFilesOnly(): Plugin {
  return {
    name: "serve-allowed-files-only",
    configureServer({ config, middlewares }) {
      const { fs, proxy = {} } = config.server;
      const places = [
        ...VITE_PARTS,
        ...fs.allow.map((place) => place.replace(`${config.root}/`, "/")),
        ...fs.allow.map((place) => normalizePath(`/@fs/${place}`)),
      ];
      const apis = Object.keys(proxy);

      middlewares.use((request, response, next) => {
        const url = urlForVite(request.originalUrl ?? "/", places, apis);
        if (url === undefined) {
          response.statusCode = 403;
          response.end();
          return;
        }
        Object.assign(request, { url });
        next();
      });
    },
  };
}

/** Vite に渡す URL を返す。断るときは undefined を返す */
function urlForVite(url: string, places: string[], apis: string[]) {
  const [rawPath = "", ...queries] = url.split("?");
  // どちらもファイルは読まない。エディターを開けるのは、この PC からだけ（open-in-editor.ts）
  const isApi = apis.some((api) => url.startsWith(api));
  if (isApi || rawPath === "/__open-in-editor") {
    return url;
  }

  const path = decodePath(rawPath);
  if (path === undefined) {
    return undefined;
  }
  const place = places.find((place) => `${path}/`.startsWith(`${place}/`));
  if (place !== undefined) {
    const isClear =
      !UNCLEAR_NAME.test(path.slice(place.length)) &&
      PLAIN_QUERY.test(queries.join("?"));
    if (isClear) {
      return url;
    }
    return undefined;
  }
  // 「/@」で始まるのは、Vite がファイルや部品を指すときの URL。ほかは、画面の URL とみなす
  if (path.startsWith("/@")) {
    return undefined;
  }
  return "/index.html";
}

/** 「%」の書き方が壊れているときは undefined を返す */
function decodePath(path: string) {
  try {
    return decodeURIComponent(path);
  } catch {
    return undefined;
  }
}
