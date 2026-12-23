import type { Plugin } from "vite";

/** ファイルをこの PC のエディターで開く Vite の機能を、ほかの機器からは使えないようにする */
export function openInEditorOnlyFromThisPc(): Plugin {
  return {
    name: "open-in-editor-only-from-this-pc",
    configureServer({ middlewares }) {
      middlewares.use("/__open-in-editor", (_request, response, next) => {
        if (response.socket?.remoteAddress !== "127.0.0.1") {
          response.statusCode = 403;
          response.end();
          return;
        }
        next();
      });
    },
  };
}
