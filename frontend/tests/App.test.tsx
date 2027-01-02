// @vitest-environment jsdom
import { QueryClientProvider } from "@tanstack/react-query";
import {
  cleanup,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {
  type AuthSession,
  confirmResetPassword,
  confirmSignUp,
  fetchAuthSession,
  resendSignUpCode,
  resetPassword,
  signIn,
  signOut,
  signUp,
} from "aws-amplify/auth";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { App } from "../src/App";
import type { PropertyDetail, SecurityNote } from "../src/api";
import { client } from "../src/api/client.gen";
import { createQueryClient } from "../src/query-client";

vi.mock("aws-amplify/auth");
vi.mock("../src/pages/ViewingPage", () => ({
  ViewingPage: () => <p>家の中</p>,
}));

// jsdom には、ダイアログを開く動きが無い
HTMLDialogElement.prototype.showModal = function showModal() {
  this.open = true;
};

// jsdom には、画面を送る動きも無い
window.scrollTo = async () => {};
const scrollIntoView = vi.fn();
Element.prototype.scrollIntoView = scrollIntoView;

const reload = vi.fn();
vi.stubGlobal("location", { ...window.location, reload });

const user = userEvent.setup();
const COMPANY = "company@example.com";
let loggedInEmail: string | undefined;

/** API の代わりに返事をする。 */
const api = vi.fn<(request: Request) => Promise<Response>>();
client.setConfig({
  baseUrl: "http://localhost",
  fetch: (request) => api(request as Request),
});

beforeEach(() => {
  loggedInEmail = undefined;
  vi.stubEnv("VITE_COGNITO_USER_POOL_ID", "ap-northeast-1_TestPool");
  vi.stubEnv("VITE_COGNITO_WEB_CLIENT_ID", "test-client");
  api.mockRejectedValue(new TypeError("API が動いていない"));
  vi.spyOn(console, "error").mockImplementation(() => {});
  vi.mocked(fetchAuthSession).mockImplementation(async () => {
    if (!loggedInEmail) return {};
    const idToken = { payload: { email: loggedInEmail } };
    if (loggedInEmail === COMPANY) {
      Object.assign(idToken.payload, { "cognito:groups": ["company"] });
    }
    return {
      tokens: { accessToken: { payload: {} }, idToken },
    } satisfies AuthSession;
  });
  vi.mocked(signIn).mockImplementation(async ({ username }) => {
    // Amplify は、前のログインが残っていると断る
    if (loggedInEmail) throw cognitoError("UserAlreadyAuthenticatedException");
    loggedInEmail = username;
    return { isSignedIn: true, nextStep: { signInStep: "DONE" } };
  });
  vi.mocked(signOut).mockImplementation(async () => {
    loggedInEmail = undefined;
  });
});

afterEach(() => {
  window.dispatchEvent(new Event("online"));
  cleanup();
  vi.resetAllMocks();
});

// jsdom には、ダイアログを開け閉めする動きが無い
HTMLDialogElement.prototype.showModal = function showModal() {
  this.open = true;
};
HTMLDialogElement.prototype.close = function close() {
  this.open = false;
};

const PROPERTY: PropertyDetail = {
  id: 7,
  name: "見本レジデンス 101",
  address: "見本県見本市 1-2",
  deal_type: "rent",
  price_yen: 285000,
  layout: "2LDK",
  floor_area_m2: 64.8,
  published: false,
  listed_at: "2026-01-01T00:00:00Z",
  scans: [],
  image_ids: [],
  categories: [],
  created_at: null,
  updated_at: null,
  overview: {},
};

interface Company {
  name: string;
  properties?: PropertyDetail[];
  securityNotes?: SecurityNote[];
}

/** 会社と、その会社の物件を返す API の代わり。 */
function answerCompany({ name, properties = [], securityNotes = [] }: Company) {
  api.mockImplementation(async ({ url }) => {
    const { pathname } = new URL(url);
    if (pathname === "/api/companies/me") return Response.json({ id: 1, name });
    if (pathname === "/api/companies/me/properties") {
      return Response.json(properties);
    }
    if (pathname.endsWith("/security-notes")) {
      return Response.json({ notes: securityNotes });
    }
    return Response.json([]);
  });
}

function open(path: string) {
  const queryClient = createQueryClient();
  // API が失敗したときに、間を空けずに試し直す
  queryClient.setDefaultOptions({
    ...queryClient.getDefaultOptions(),
    queries: { retryDelay: 0 },
  });
  render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[path]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return queryClient;
}

/** Cognito が返すエラー。種類は name で見分ける。 */
function cognitoError(name: string, message = "message from Cognito") {
  return Object.assign(new Error(message), { name });
}

async function fillIn(label: RegExp, value: string) {
  await user.type(await screen.findByLabelText(label), value);
}

async function press(name: string) {
  await user.click(await screen.findByRole("button", { name }));
}

async function fillInCredentials(email = "Person@Example.com") {
  await fillIn(/メールアドレス/, email);
  await fillIn(/パスワード/, "correct horse");
}

const credentials = {
  username: "person@example.com",
  password: "correct horse",
};

test("ログインしていなければログインの画面を出し、ログインしたら、開こうとした画面に戻す", async () => {
  open("/properties/1/viewing");
  await fillInCredentials();
  expect(screen.queryByText("家の中")).toBeNull();

  await press("ログイン");

  expect(await screen.findByText("家の中")).toBeTruthy();
  expect(signIn).toHaveBeenCalledWith(credentials);
});

test("アカウントを作って、届いたコードを入れると、そのままログインする", async () => {
  open("/properties/1/viewing");
  await user.click(
    await screen.findByRole("link", { name: "アカウントを作る" }),
  );
  await fillInCredentials();
  await press("アカウントを作る");
  expect(signUp).toHaveBeenCalledWith(credentials);

  await screen.findByText("person@example.com");
  await fillIn(/に届いたコード/, " １２３456 ");
  await press("確認してログインする");

  expect(await screen.findByText("家の中")).toBeTruthy();
  expect(confirmSignUp).toHaveBeenCalledWith({
    username: "person@example.com",
    confirmationCode: "123456",
  });
  expect(signIn).toHaveBeenCalledWith(credentials);
});

test("コードを入れないままだった人がログインすると、コードを送り直して続きに進む", async () => {
  vi.mocked(signIn).mockResolvedValueOnce({
    isSignedIn: false,
    nextStep: { signInStep: "CONFIRM_SIGN_UP" },
  });
  open("/login");
  await fillInCredentials();
  await press("ログイン");

  await fillIn(/に届いたコード/, "123456");
  expect(resendSignUpCode).toHaveBeenCalledWith({
    username: "person@example.com",
  });
  await press("確認してログインする");

  expect(await screen.findByText("ログイン：person@example.com")).toBeTruthy();
});

test("確認のあとのログインに失敗しても、同じコードでやり直せる", async () => {
  vi.mocked(signIn).mockRejectedValueOnce(cognitoError("NetworkError"));
  open("/signup");
  await fillInCredentials();
  await press("アカウントを作る");
  await fillIn(/に届いたコード/, "123456");
  await press("確認してログインする");
  await screen.findByText("つながりませんでした。通信の状態を確かめてください");

  // Cognito は、確認の済んだ人のコードを受け付けない
  vi.mocked(confirmSignUp).mockRejectedValueOnce(
    cognitoError("NotAuthorizedException"),
  );
  await press("確認してログインする");

  expect(await screen.findByText("ログイン：person@example.com")).toBeTruthy();
});

test("アドレスを間違えて登録したら、入れ直せる", async () => {
  open("/signup");
  await fillInCredentials();
  await press("アカウントを作る");

  await press("メールアドレスの入力へ戻る");
  const email = await screen.findByLabelText(/メールアドレス/);
  expect(email).toHaveProperty("value", "person@example.com");
  await user.clear(email);
  await fillInCredentials();
  await press("アカウントを作る");

  await screen.findByLabelText(/に届いたコード/);
  expect(signUp).toHaveBeenCalledTimes(2);
});

test("「ログイン」を続けて 2 回押しても、1 回だけログインする", async () => {
  open("/login");
  await fillInCredentials();
  const button = screen.getByRole("button", { name: "ログイン" });

  button.click();
  button.click();

  await screen.findByText("ログイン：person@example.com");
  expect(signIn).toHaveBeenCalledTimes(1);
});

test("確認の返事を待つ間は、コードを送り直しても、もう一度押せない", async () => {
  vi.mocked(confirmSignUp).mockReturnValueOnce(new Promise(() => {}));
  open("/signup");
  await fillInCredentials();
  await press("アカウントを作る");
  await fillIn(/に届いたコード/, "123456");
  await press("確認してログインする");

  await press("コードを送り直す");
  await screen.findByText("コードを送り直しました");

  const button = screen.getByRole("button", { name: "確認してログインする" });
  expect(button).toHaveProperty("disabled", true);
});

/** パスワードを忘れた人が、届いたコードと、新しいパスワードを入れるところまで。 */
async function resetForgottenPassword(code: string) {
  await user.click(
    await screen.findByRole("link", { name: "パスワードを忘れた" }),
  );
  await fillIn(/メールアドレス/, "Person@Example.com");
  await press("コードを送る");
  await fillIn(/に届いたコード/, code);
  await fillIn(/新しいパスワード/, "correct horse");
  await press("変更してログインする");
}

test("パスワードを忘れた人は、届いたコードで決め直すと、そのままログインする", async () => {
  open("/properties/1/viewing");
  await resetForgottenPassword(" １２３456 ");

  expect(await screen.findByText("家の中")).toBeTruthy();
  expect(resetPassword).toHaveBeenCalledWith({
    username: "person@example.com",
  });
  expect(confirmResetPassword).toHaveBeenCalledWith({
    username: "person@example.com",
    confirmationCode: "123456",
    newPassword: "correct horse",
  });
  expect(signIn).toHaveBeenCalledWith(credentials);
});

test("パスワードを決め直したあとのログインに失敗したら、ログインだけをやり直す", async () => {
  vi.mocked(signIn).mockRejectedValueOnce(cognitoError("NetworkError"));
  open("/login");
  await resetForgottenPassword("123456");
  await screen.findByText("つながりませんでした。通信の状態を確かめてください");

  await press("変更してログインする");

  expect(await screen.findByText("ログイン：person@example.com")).toBeTruthy();
  expect(confirmResetPassword).toHaveBeenCalledTimes(1);
});

test("パスワードを決め直すコードを間違えたら、送り直せる", async () => {
  vi.mocked(confirmResetPassword).mockRejectedValueOnce(
    cognitoError("CodeMismatchException"),
  );
  open("/login");
  await resetForgottenPassword("000000");
  await screen.findByText("確認コードが違います");

  await press("コードを送り直す");

  await screen.findByText("コードを送り直しました");
  expect(screen.queryByText("確認コードが違います")).toBeNull();
  expect(resetPassword).toHaveBeenCalledTimes(2);
  expect(signIn).not.toHaveBeenCalled();
});

test("登録の無いアドレスでも、登録の有無が分からないように、同じ画面に進む", async () => {
  vi.mocked(resetPassword).mockRejectedValueOnce(
    cognitoError("InvalidParameterException"),
  );
  open("/reset-password");
  await fillIn(/メールアドレス/, "nobody@example.com");
  await press("コードを送る");

  await screen.findByText("登録のあるアドレスなら、コードが届きます");
});

test("通信が途切れて前のログインが残っていても、ログインし直せる", async () => {
  loggedInEmail = "person@example.com";
  vi.mocked(fetchAuthSession).mockRejectedValueOnce(
    cognitoError("NetworkError"),
  );
  open("/login");
  await fillInCredentials();
  await press("ログイン");

  expect(await screen.findByText("ログイン：person@example.com")).toBeTruthy();
});

test("前の人のトークンの更新の途中でログインしても、前の人のログインに戻らない", async () => {
  loggedInEmail = "previous@example.com";
  vi.mocked(fetchAuthSession).mockRejectedValueOnce(
    cognitoError("NetworkError"),
  );
  open("/login");
  await fillInCredentials();
  let finishRefresh = () => {};
  vi.mocked(fetchAuthSession).mockReturnValueOnce(
    new Promise((resolve) => {
      finishRefresh = () => {
        // Amplify は、更新したトークンの持ち主を、ログイン中の人として保存する
        loggedInEmail = "previous@example.com";
        resolve({});
      };
    }),
  );

  await press("ログイン");
  finishRefresh();

  expect(await screen.findByText("ログイン：person@example.com")).toBeTruthy();
});

test.each([
  ["NotAuthorizedException", "メールアドレスかパスワードが違います"],
  ["NetworkError", "つながりませんでした。通信の状態を確かめてください"],
  [
    "InternalErrorException",
    "うまくいきませんでした。時間をおいて試してください",
  ],
])("ログインできなければ、理由を出す：%s", async (name, message) => {
  vi.mocked(signIn).mockRejectedValueOnce(cognitoError(name));
  open("/login");
  await fillInCredentials();
  await press("ログイン");

  expect((await screen.findByText(message)).role).toBe("alert");
});

test("通信が切れているときに押しても、待たせずに知らせる", async () => {
  vi.mocked(signIn).mockRejectedValueOnce(cognitoError("NetworkError"));
  open("/login");
  await fillInCredentials();
  window.dispatchEvent(new Event("offline"));

  await press("ログイン");

  await screen.findByText("つながりませんでした。通信の状態を確かめてください");
});

test("続けて間違えてロックされている間は、パスワードが違うとは言わない", async () => {
  vi.mocked(signIn).mockRejectedValueOnce(
    cognitoError("NotAuthorizedException", "Password attempts exceeded"),
  );
  open("/login");
  await fillInCredentials();
  await press("ログイン");

  await screen.findByText("回数の上限に達しました。時間をおいて試してください");
});

test.each([
  [
    "UsernameExistsException",
    "このメールアドレスは登録済みです。ログインしてください",
  ],
  [
    "InvalidPasswordException",
    "パスワードは、英小文字を含む 8 文字以上にしてください",
  ],
  [
    "InvalidParameterException",
    "入力の形が正しくありません。もう一度確かめてください",
  ],
])("アカウントを作れなければ、理由を出す：%s", async (name, message) => {
  vi.mocked(signUp).mockRejectedValueOnce(cognitoError(name));
  open("/signup");
  await fillInCredentials();
  await press("アカウントを作る");

  expect((await screen.findByText(message)).role).toBe("alert");
});

test("コードを送り直すと、前のエラーを消して、送り直したことを知らせる", async () => {
  vi.mocked(confirmSignUp).mockRejectedValueOnce(
    cognitoError("CodeMismatchException"),
  );
  open("/signup");
  await fillInCredentials();
  await press("アカウントを作る");
  await fillIn(/に届いたコード/, "000000");
  await press("確認してログインする");
  await screen.findByText("確認コードが違います");

  await press("コードを送り直す");

  await screen.findByText("コードを送り直しました");
  expect(screen.queryByText("確認コードが違います")).toBeNull();
  expect(resendSignUpCode).toHaveBeenCalledWith({
    username: "person@example.com",
  });
});

test("ログアウトすると、ログインしていない表示に戻り、前の人のデータと入力を捨てる", async () => {
  loggedInEmail = "person@example.com";
  const queryClient = open("/");
  queryClient.setQueryData(["その人だけのデータ"], "会話");

  await press("マイページ");
  expect(signOut).not.toHaveBeenCalled();
  await press("ログアウト");

  expect(await screen.findByRole("link", { name: "ログイン" })).toBeTruthy();
  expect(signOut).toHaveBeenCalled();
  expect(queryClient.getQueryData(["その人だけのデータ"])).toBeUndefined();
  expect(reload).toHaveBeenCalled();
});

test("トークンの更新の途中でログアウトすると、更新が済んでから消す", async () => {
  loggedInEmail = "person@example.com";
  open("/");
  await press("マイページ");
  let finishRefresh = () => {};
  vi.mocked(fetchAuthSession).mockReturnValueOnce(
    new Promise((resolve) => {
      finishRefresh = () => resolve({});
    }),
  );

  await press("ログアウト");
  expect(signOut).not.toHaveBeenCalled();
  finishRefresh();

  expect(await screen.findByRole("link", { name: "ログイン" })).toBeTruthy();
  expect(signOut).toHaveBeenCalled();
});

test("通信が切れていても、ログアウトできる", async () => {
  loggedInEmail = "person@example.com";
  open("/");
  await press("マイページ");
  window.dispatchEvent(new Event("offline"));
  // 期限の切れたトークンは、更新できない
  vi.mocked(fetchAuthSession).mockRejectedValueOnce(
    cognitoError("NetworkError"),
  );

  await press("ログアウト");

  expect(await screen.findByRole("link", { name: "ログイン" })).toBeTruthy();
  expect(reload).not.toHaveBeenCalled();
});

test("ログインが済んだら、送ったパスワードの記録を残さない", async () => {
  const queryClient = open("/login");
  await fillInCredentials();
  await press("ログイン");
  await screen.findByText("ログイン：person@example.com");

  await waitFor(() =>
    expect(queryClient.getMutationCache().getAll()).toHaveLength(0),
  );
});

test("API がログインを確かめられなければ、知らせる", async () => {
  loggedInEmail = "person@example.com";
  open("/");

  await screen.findByText(/^ログインを確かめられませんでした/);
});

test.each(["/unknown", "/company/unknown"])(
  "無いアドレス %s を開いたら、知らせて、トップページに戻れる",
  async (path) => {
    open(path);
    await screen.findByText("ページが見つかりません");

    await user.click(screen.getByRole("link", { name: "トップページへ" }));

    expect(await screen.findByRole("link", { name: "ログイン" })).toBeTruthy();
  },
);

test("ログインしていない人には、物件の一覧を読みに行かない", async () => {
  open("/");

  await screen.findByRole("link", { name: "ログイン" });
  const paths = api.mock.calls.map(([{ url }]) => new URL(url).pathname);
  expect(paths).not.toContain("/api/properties");
});

test("ログイン済みなら、ログインの画面を飛ばす", async () => {
  loggedInEmail = "person@example.com";
  open("/login");

  expect(await screen.findByText("ログイン：person@example.com")).toBeTruthy();
});

test("会社がログインすると、物件の管理に移り、会社名を出す", async () => {
  answerCompany({ name: "見本不動産" });
  open("/login");
  await fillInCredentials(COMPANY);
  await press("ログイン");

  expect(await screen.findByText("見本不動産")).toBeTruthy();
});

/** 前の人のトークンの更新が終わる前にボタンを押し、待つ間に、別のウィンドウから戻る。 */
async function pressDuringRefresh(name: string) {
  let finishRefresh = () => {};
  vi.mocked(fetchAuthSession).mockReturnValueOnce(
    new Promise((resolve) => {
      finishRefresh = () => resolve({});
    }),
  );
  await press(name);
  // 残っていた前の人のログインを読み直す
  const readings = vi.mocked(fetchAuthSession).mock.calls.length;
  window.dispatchEvent(new Event("visibilitychange"));
  await waitFor(() =>
    expect(vi.mocked(fetchAuthSession).mock.calls.length).toBeGreaterThan(
      readings,
    ),
  );
  await new Promise((resolve) => setTimeout(resolve, 50));
  finishRefresh();
}

function leavePreviousLogin(email: string) {
  loggedInEmail = email;
  vi.mocked(fetchAuthSession).mockRejectedValueOnce(
    cognitoError("NetworkError"),
  );
}

test("前の会社のログインが残っていても、その会社の画面は開かず、次の会社の画面に移る", async () => {
  answerCompany({ name: "前の会社" });
  leavePreviousLogin(COMPANY);
  const queryClient = open("/login");
  queryClient.setQueryData(["前の人だけのデータ"], "会話");
  await fillInCredentials(COMPANY);

  await pressDuringRefresh("ログイン");
  expect(screen.queryByText("前の会社")).toBeNull();
  answerCompany({ name: "次の会社" });

  expect(await screen.findByText("次の会社")).toBeTruthy();
  expect(queryClient.getQueryData(["前の人だけのデータ"])).toBeUndefined();
});

test("前の人のログインが残っていても、ログインに失敗したら、理由を出す", async () => {
  vi.mocked(signIn).mockRejectedValueOnce(
    cognitoError("NotAuthorizedException"),
  );
  leavePreviousLogin("previous@example.com");
  open("/login");
  await fillInCredentials();

  await pressDuringRefresh("ログイン");

  await screen.findByText("メールアドレスかパスワードが違います");
  expect(screen.queryByText(/previous@example.com/)).toBeNull();
});

test("前の人のログインが残っていても、確認がまだの人は、コードの入力に進む", async () => {
  vi.mocked(signIn).mockResolvedValueOnce({
    isSignedIn: false,
    nextStep: { signInStep: "CONFIRM_SIGN_UP" },
  });
  leavePreviousLogin("previous@example.com");
  open("/login");
  await fillInCredentials();

  await pressDuringRefresh("ログイン");

  expect(await screen.findByLabelText(/に届いたコード/)).toBeTruthy();
});

test("前の人のログインが残っていても、確認のあとのログインに失敗したら、理由を出す", async () => {
  vi.mocked(signIn).mockRejectedValueOnce(cognitoError("NetworkError"));
  leavePreviousLogin("previous@example.com");
  open("/signup");
  await fillInCredentials();
  await press("アカウントを作る");
  await fillIn(/に届いたコード/, "123456");

  await pressDuringRefresh("確認してログインする");

  await screen.findByText("つながりませんでした。通信の状態を確かめてください");
  expect(screen.queryByText(/previous@example.com/)).toBeNull();
});

test("前の人のログインが残っていても、確認コードを間違えたら、入れ直せる", async () => {
  vi.mocked(confirmSignUp).mockRejectedValueOnce(
    cognitoError("CodeMismatchException"),
  );
  leavePreviousLogin("previous@example.com");
  open("/signup");
  await fillInCredentials();
  await press("アカウントを作る");
  await fillIn(/に届いたコード/, "000000");

  await press("確認してログインする");

  await screen.findByText("確認コードが違います");
});

test("会社がトップページを開いても、一般ユーザーとしては扱わない", async () => {
  answerCompany({ name: "見本不動産" });
  loggedInEmail = COMPANY;
  open("/");

  await user.click(await screen.findByRole("link", { name: "物件の管理" }));

  await screen.findByText("見本不動産");
  const paths = api.mock.calls.map(([{ url }]) => new URL(url).pathname);
  expect(paths).toContain("/api/companies/me");
  expect(paths).not.toContain("/api/users/me");
});

test("一般ユーザーは、物件の管理を開けない", async () => {
  loggedInEmail = "person@example.com";
  open("/company");

  expect(await screen.findByText("ログイン：person@example.com")).toBeTruthy();
  expect(screen.queryByText(/物件の管理/)).toBeNull();
});

test("会社の登録が済んでいなければ、API が返した理由をすぐに出す", async () => {
  const detail = "会社がまだ登録されていません";
  api.mockImplementation(async () =>
    Response.json({ detail }, { status: 403 }),
  );
  loggedInEmail = COMPANY;
  open("/company");

  expect((await screen.findByText(detail)).role).toBe("alert");
  const paths = api.mock.calls.map(([{ url }]) => new URL(url).pathname);
  expect(paths.filter((path) => path === "/api/companies/me")).toHaveLength(1);
});

test("会社を確かめる API が一度失敗しても、試し直して会社名を出す", async () => {
  answerCompany({ name: "見本不動産" });
  api.mockRejectedValueOnce(new TypeError("API が再起動している"));
  loggedInEmail = COMPANY;
  open("/company");

  expect(await screen.findByText("見本不動産")).toBeTruthy();
});

test("API が会社を確かめられなければ、知らせる", async () => {
  loggedInEmail = COMPANY;
  open("/company");

  await screen.findByText(/^ログインを確かめられませんでした/);
});

test("物件の管理でログアウトすると、ログインの画面に戻る", async () => {
  loggedInEmail = COMPANY;
  open("/company");

  await press("マイページ");
  await press("ログアウト");

  expect(await screen.findByLabelText("パスワード")).toBeTruthy();
  expect(signOut).toHaveBeenCalled();
});

test("マイページから、ログアウトできる。プロフィールは、まだ使えない", async () => {
  loggedInEmail = "person@example.com";
  open("/");
  await press("マイページ");

  const profile = screen.getByRole("button", { name: /プロフィール.*準備中/ });
  expect(profile).toHaveProperty("disabled", true);
  await press("ログアウト");

  expect(await screen.findByRole("link", { name: "ログイン" })).toBeTruthy();
  expect(signOut).toHaveBeenCalled();
});

test("マイページは、閉じるボタンか、外を押すと閉じる", async () => {
  loggedInEmail = "person@example.com";
  open("/");
  await press("マイページ");
  const dialog = screen.getByRole("dialog");

  await user.click(screen.getByText("ログイン：person@example.com"));
  expect(dialog).toHaveProperty("open", true);
  await press("閉じる");
  expect(dialog).toHaveProperty("open", false);

  await press("マイページ");
  await user.click(dialog);
  expect(dialog).toHaveProperty("open", false);
});

test("物件の管理のカードを押すと、公開していない物件も、詳細画面が開く", async () => {
  answerCompany({ name: "見本不動産", properties: [PROPERTY] });
  loggedInEmail = COMPANY;
  open("/company");

  const card = await screen.findByRole("link", { name: "見本レジデンス 101" });
  expect(
    screen
      .getByRole("switch", { name: "見本レジデンス 101 の公開" })
      .getAttribute("aria-checked"),
  ).toBe("false");
  await user.click(card);

  const viewing = await screen.findByRole("link", { name: "内見する" });
  expect(viewing.getAttribute("href")).toBe("/properties/7/viewing");
  const settings = within(
    screen.getByRole("navigation", { name: "物件の設定" }),
  ).getAllByRole("link");
  expect(
    settings.map((link) => [link.textContent, link.getAttribute("href")]),
  ).toEqual([
    ["物件情報", "/company/properties/7/information"],
    ["間取り図", "/company/properties/7/floor-plans"],
    ["資料", "/company/properties/7/documents"],
    ["内見用の URL", "/company/properties/7/viewing-links"],
    ["メモ", "/company/properties/7/memos"],
  ]);
  expect(scrollIntoView).not.toHaveBeenCalled();
});

test("防犯の指摘がある物件だけ、設定に「防犯」を出す", async () => {
  const note: SecurityNote = {
    object_id: 1,
    name: "窓 1",
    severity: "high",
    evidence: [],
    text: "書いた文",
  };
  answerCompany({
    name: "見本不動産",
    properties: [PROPERTY],
    securityNotes: [note],
  });
  loggedInEmail = COMPANY;
  open("/company/properties/7");

  const tab = await screen.findByRole("link", { name: "防犯" });
  expect(tab.getAttribute("href")).toBe("/company/properties/7/security");
});

test("設定の URL を直接開くと、詳細画面の中で、その設定が開く", async () => {
  answerCompany({ name: "見本不動産", properties: [PROPERTY] });
  loggedInEmail = COMPANY;
  open("/company/properties/7/documents");

  await screen.findByRole("heading", { name: "見本レジデンス 101" });
  await screen.findByText("資料はまだありません");
  expect(scrollIntoView).toHaveBeenCalledTimes(1);
  for (const name of ["資料", "物件の管理"]) {
    expect(
      screen.getByRole("link", { name }).getAttribute("aria-current"),
    ).toBe("page");
  }
});

test.each([
  ["/company/properties/8", "物件が見つかりません"],
  ["/properties/8", "この物件は、掲載が終わったか、まだ公開されていません"],
])("見られない物件の詳細画面 %s を開いたら、知らせる", async (path, text) => {
  answerCompany({ name: "見本不動産", properties: [PROPERTY] });
  loggedInEmail = COMPANY;
  open(path);

  expect((await screen.findByText(text)).role).toBe("alert");
});

test("会社が物件を開くと、画面を送らずに、物件情報を選んで出す", async () => {
  const scrolled = vi.fn();
  Element.prototype.scrollIntoView = scrolled;
  loggedInEmail = COMPANY;
  answerCompany({ name: "見本不動産", properties: [PROPERTY] });

  open("/company/properties/7");

  await screen.findByRole("button", { name: "Edit" });
  const tab = screen.getByRole("link", { name: "物件情報" });
  expect(tab.getAttribute("aria-current")).toBe("page");
  expect(scrolled).not.toHaveBeenCalled();

  // 自分で選んだ設定は、これまでどおり、画面の一番上まで送る
  await user.click(screen.getByRole("link", { name: "資料" }));
  await waitFor(() => expect(scrolled).toHaveBeenCalled());
});
