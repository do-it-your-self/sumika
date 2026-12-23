import { Amplify } from "aws-amplify";
import {
  confirmSignUp,
  fetchAuthSession,
  resendSignUpCode,
  signIn,
  signOut,
  signUp,
} from "aws-amplify/auth";
import { cognitoUserPoolsTokenProvider } from "aws-amplify/auth/cognito";
import { sessionStorage } from "aws-amplify/utils";
import type { Credentials } from "./credentials";

// Cognito とのやり取り。Amplify を使うのは、このファイルだけにする

/** 画面を描く前に、1 回だけ呼ぶ。 */
export function configureCognito() {
  const userPoolId = import.meta.env.VITE_COGNITO_USER_POOL_ID;
  const userPoolClientId = import.meta.env.VITE_COGNITO_WEB_CLIENT_ID;
  if (!userPoolId || !userPoolClientId) {
    console.warn(
      "ログインを使うには、VITE_COGNITO_USER_POOL_ID と VITE_COGNITO_WEB_CLIENT_ID を設定してください（.env.example を参照）",
    );
  }
  Amplify.configure({ Auth: { Cognito: { userPoolId, userPoolClientId } } });

  // 何日も使えるトークンを、新しいタブに引き継がない場所に置く。
  // 閉じたタブを開き直すと戻ってくるので、共用のパソコンではログアウトが要る。
  // configure は置き場所を localStorage に戻すので、そのあとに呼ぶ
  cognitoUserPoolsTokenProvider.setKeyValueStorage(sessionStorage);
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

/** ログインする。アカウントの確認がまだなら、確認コードを送り直して "codeSent" を返す。 */
export async function logIn({
  email,
  password,
}: Credentials): Promise<"loggedIn" | "codeSent"> {
  // 前のログインが残っていると、Amplify が新しいログインを断る。
  // 通信が途切れて、ログイン中かどうかを確かめられなかったときに残る
  await signOut();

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

/** API に送るアクセストークン。期限が切れていれば、更新してから返す。 */
export async function getAccessToken(): Promise<string | undefined> {
  const { tokens } = await fetchAuthSession();
  return tokens?.accessToken.toString();
}
