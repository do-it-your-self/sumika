// @vitest-environment jsdom
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import {
  configureCognito,
  getAccessToken,
  getLoggedInUser,
  onLoginChangedInAnotherTab,
  readViewingQuality,
  writeViewingQuality,
} from "../../src/authentication/cognito";

afterEach(() => {
  localStorage.clear();
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

/** 期限の切れていないトークン。署名は、ブラウザーでは確かめない。 */
function token(claims: object, secondsLeft = 3600) {
  const iat = Math.floor(Date.now() / 1000);
  const exp = iat + secondsLeft;
  return ["{}", JSON.stringify({ iat, exp, ...claims }), ""]
    .map(btoa)
    .join(".");
}

const client = "CognitoIdentityServiceProvider.test-client";

function saveLogin(claims = {}) {
  localStorage.setItem(`${client}.LastAuthUser`, "person");
  localStorage.setItem(
    `${client}.person.accessToken`,
    token({ sub: "person" }),
  );
  localStorage.setItem(
    `${client}.person.idToken`,
    token({ email: "person@example.com", ...claims }),
  );
}

beforeEach(() => {
  vi.stubEnv("VITE_COGNITO_USER_POOL_ID", "ap-northeast-1_TestPool");
  vi.stubEnv("VITE_COGNITO_WEB_CLIENT_ID", "test-client");
  configureCognito();
});

test("新しいタブやブラウザーの開き直しでも使えるように、ログインを localStorage から読む", async () => {
  expect(await getLoggedInUser()).toBeNull();

  saveLogin();
  expect(await getLoggedInUser()).toEqual({
    email: "person@example.com",
    isCompany: false,
  });
});

test("アクセストークンの期限が切れていたら、ログインし直さずに更新する", async () => {
  saveLogin();
  const expired = token({ sub: "person" }, -60);
  const renewed = token({ sub: "person", renewed: true });
  localStorage.setItem(`${client}.person.accessToken`, expired);
  localStorage.setItem(`${client}.person.refreshToken`, "refresh-token");
  const fetch = vi.fn(async () =>
    Response.json({
      AuthenticationResult: {
        AccessToken: renewed,
        IdToken: token({ email: "person@example.com" }),
      },
    }),
  );
  vi.stubGlobal("fetch", fetch);

  expect(await getAccessToken()).toBe(renewed);
  expect(await getAccessToken()).toBe(renewed);
  expect(fetch).toHaveBeenCalledOnce();
  expect(localStorage.getItem(`${client}.person.refreshToken`)).toBe(
    "refresh-token",
  );
});

test("ほかのタブでのログインとログアウトだけを知らせる", () => {
  const callback = vi.fn();
  onLoginChangedInAnotherTab(callback);
  const change = (key: string) =>
    window.dispatchEvent(new StorageEvent("storage", { key }));

  change("another-key");
  change(`${client}.person.accessToken`);
  expect(callback).not.toHaveBeenCalled();

  change(`${client}.person.refreshToken`);
  expect(callback).toHaveBeenCalledOnce();
});

test("会社かどうかを、Cognito のグループで見分ける", async () => {
  saveLogin({ "cognito:groups": ["company"] });
  expect(await getLoggedInUser()).toMatchObject({ isCompany: true });

  saveLogin({ "cognito:groups": ["another-group"] });
  expect(await getLoggedInUser()).toMatchObject({ isCompany: false });
});

test("内見の品質を、アカウントの属性に書き、そこから読む", async () => {
  saveLogin();
  const attributes = [{ Name: "email", Value: "person@example.com" }];
  const fetch = vi.fn(async (_url: URL, { headers, body }: RequestInit) => {
    const operation = new Headers(headers).get("x-amz-target");
    if (operation?.endsWith(".UpdateUserAttributes")) {
      attributes.push(...JSON.parse(String(body)).UserAttributes);
      return Response.json({});
    }
    return Response.json({ Username: "person", UserAttributes: attributes });
  });
  vi.stubGlobal("fetch", fetch);

  expect(await readViewingQuality()).toBeUndefined();
  await writeViewingQuality("low");

  expect(attributes.at(-1)).toEqual({
    Name: "custom:viewing_quality",
    Value: "low",
  });
  expect(await readViewingQuality()).toBe("low");
});
