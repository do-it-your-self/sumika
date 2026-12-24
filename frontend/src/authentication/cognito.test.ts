// @vitest-environment jsdom
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { configureCognito, getLoggedInUser } from "./cognito";

afterEach(() => {
  localStorage.clear();
  sessionStorage.clear();
  vi.unstubAllEnvs();
});

/** 期限の切れていないトークン。署名は、ブラウザーでは確かめない。 */
function token(claims: object) {
  const exp = Math.floor(Date.now() / 1000) + 3600;
  return ["{}", JSON.stringify({ exp, ...claims }), ""].map(btoa).join(".");
}

function saveLogin(storage: Storage, claims = {}) {
  const client = "CognitoIdentityServiceProvider.test-client";
  storage.setItem(`${client}.LastAuthUser`, "person");
  storage.setItem(`${client}.person.accessToken`, token({ sub: "person" }));
  storage.setItem(
    `${client}.person.idToken`,
    token({ email: "person@example.com", ...claims }),
  );
}

beforeEach(() => {
  vi.stubEnv("VITE_COGNITO_USER_POOL_ID", "ap-northeast-1_TestPool");
  vi.stubEnv("VITE_COGNITO_WEB_CLIENT_ID", "test-client");
  configureCognito();
});

test("ログインは、新しいタブに引き継がない sessionStorage に持つ", async () => {
  saveLogin(localStorage);
  expect(await getLoggedInUser()).toBeNull();

  saveLogin(sessionStorage);
  expect(await getLoggedInUser()).toEqual({
    email: "person@example.com",
    isCompany: false,
  });
});

test("会社かどうかを、Cognito のグループで見分ける", async () => {
  saveLogin(sessionStorage, { "cognito:groups": ["company"] });
  expect(await getLoggedInUser()).toMatchObject({ isCompany: true });

  saveLogin(sessionStorage, { "cognito:groups": ["another-group"] });
  expect(await getLoggedInUser()).toMatchObject({ isCompany: false });
});
