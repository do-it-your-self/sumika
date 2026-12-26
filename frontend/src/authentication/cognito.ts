import { Amplify } from "aws-amplify";
import {
  confirmResetPassword,
  confirmSignUp,
  fetchAuthSession,
  fetchUserAttributes,
  resendSignUpCode,
  resetPassword,
  signIn,
  signOut,
  signUp,
  updateUserAttributes,
} from "aws-amplify/auth";
import type { Credentials } from "./credentials";

// Cognito とのやり取り。Amplify を使うのは、このファイルだけにする

/** 画面を描く前に、1 回だけ呼ぶ。 */
export function configureCognito() {
  const userPoolId = import.meta.env.VITE_COGNITO_USER_POOL_ID;
  const userPoolClientId = import.meta.env.VITE_COGNITO_WEB_CLIENT_ID;
  if (!userPoolId || !userPoolClientId) {
    console.warn(
      "ログインを使うには、VITE_COGNITO_USER_POOL_ID と VITE_COGNITO_WEB_CLIENT_ID を設定してください（frontend/.env を参照）",
    );
  }
  // トークンは localStorage に入り、新しいタブでも、ブラウザーを開き直しても、
  // ログインしたままになる。共用のパソコンでは、ログアウトが要る
  Amplify.configure({ Auth: { Cognito: { userPoolId, userPoolClientId } } });
}

/** ほかのタブでログインかログアウトをしたときに呼ぶ。トークンは、どのタブも同じものを使う。 */
export function onLoginChangedInAnotherTab(callback: () => void) {
  // このタブで書き換えたときは、storage のイベントは起きない
  window.addEventListener("storage", ({ key }) => {
    // 更新用トークンは、ログインとログアウトのときだけ変わる。
    // ほかのトークンのあとに書かれるので、ここで読めば、新しい人のものがそろっている
    if (
      key?.startsWith("CognitoIdentityServiceProvider.") &&
      key.endsWith(".refreshToken")
    ) {
      callback();
    }
  });
}

/** アカウントを作る。確認コードがメールで届く。 */
export async function createAccount({ email, password }: Credentials) {
  await signUp({ username: email, password });
}

/** 届いた確認コードを確かめて、アカウントを使えるようにする。 */
export async function confirmAccount(email: string, code: string) {
  try {
    await confirmSignUp({ username: email, confirmationCode: code });
  } catch (error) {
    // もう確認が済んでいる。確認のあとのログインだけに失敗して、やり直したときに起きる
    if (error instanceof Error && error.name === "NotAuthorizedException") {
      return;
    }
    throw error;
  }
}

export async function resendCode(email: string) {
  await resendSignUpCode({ username: email });
}

/** パスワードを決め直すための確認コードを、メールで送る。登録の無いアドレスでも、失敗しない。 */
export async function sendPasswordResetCode(email: string) {
  try {
    await resetPassword({ username: email });
  } catch (error) {
    // Cognito は、登録の無いアドレスに、成功とこのエラーを交互に返す。
    // 登録の有無が分からないように、どちらも同じ扱いにする
    if (error instanceof Error && error.name === "InvalidParameterException") {
      return;
    }
    throw error;
  }
}

/** 届いた確認コードを確かめて、パスワードを変える。コードは 1 回しか使えない。 */
export async function changePassword(
  { email, password }: Credentials,
  code: string,
) {
  await confirmResetPassword({
    username: email,
    confirmationCode: code,
    newPassword: password,
  });
}

/** ログインする。アカウントの確認がまだなら、確認コードを送り直して "codeSent" を返す。 */
export async function logIn({
  email,
  password,
}: Credentials): Promise<"loggedIn" | "codeSent"> {
  // 前のログインが残っていると、Amplify が新しいログインを断る。
  // 通信が途切れて、ログイン中かどうかを確かめられなかったときに残る
  await logOut();

  const { nextStep } = await signIn({ username: email, password });
  if (nextStep.signInStep === "DONE") return "loggedIn";
  if (nextStep.signInStep === "CONFIRM_SIGN_UP") {
    await resendCode(email);
    return "codeSent";
  }
  throw new Error(`${nextStep.signInStep} の手順には対応していません`);
}

/** ログアウトする。Cognito でも、このログインのトークンを更新できなくする。 */
export async function logOut() {
  // トークンを更新している途中なら、終わるのを待つ。
  // 待たないと、ログアウトしたあとに届いた新しいトークンが、ブラウザーに残る
  await fetchAuthSession().catch(() => {});
  await signOut();
}

export interface LoggedInUser {
  email: string;
  /** 不動産会社か。出す画面を選ぶために使う。会社だけの操作は、API が確かめて断る */
  isCompany: boolean;
}

/** ログイン中の人。ログインしていなければ null。 */
export async function getLoggedInUser(): Promise<LoggedInUser | null> {
  const { tokens } = await fetchAuthSession();
  if (!tokens?.idToken) return null;
  const { email, "cognito:groups": groups } = tokens.idToken.payload;
  return {
    email: String(email),
    isCompany: Array.isArray(groups) && groups.includes("company"),
  };
}

/** 内見の品質を入れる属性。infra/cognito の schema で足している */
const VIEWING_QUALITY = "custom:viewing_quality";

/** ログイン中の人が選んだ、内見の品質。選んでいなければ undefined。 */
export async function readViewingQuality(): Promise<string | undefined> {
  const attributes = await fetchUserAttributes();
  return attributes[VIEWING_QUALITY];
}

export async function writeViewingQuality(quality: string) {
  await updateUserAttributes({
    userAttributes: { [VIEWING_QUALITY]: quality },
  });
}

/** API に送るアクセストークン。期限が切れていれば、更新してから返す。 */
export async function getAccessToken(): Promise<string | undefined> {
  const { tokens } = await fetchAuthSession();
  return tokens?.accessToken.toString();
}
