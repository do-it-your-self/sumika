type Settings = {
  /** API のアドレス。デプロイのときに渡す。 */
  API_ORIGIN: string;
};

/** /api/ へのリクエストを API に中継する。画面と同じアドレスで呼べるので、CORS の設定が要らない。 */
export default {
  fetch(request: Request, settings: Settings): Promise<Response> {
    const api = new URL(settings.API_ORIGIN);
    const url = new URL(request.url);
    url.protocol = api.protocol;
    url.host = api.host;
    return fetch(new Request(url, request));
  },
};
