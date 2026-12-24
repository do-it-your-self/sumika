// @vitest-environment jsdom
import { afterEach, expect, test, vi } from "vitest";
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

function saveLogin(storage: Storage) {
  const client = "CognitoIdentityServiceProvider.test-client";
  storage.setItem(`${client}.LastAuthUser`, "person");
  storage.setItem(`${client}.person.accessToken`, token({ sub: "person" }));
  storage.setItem(
    `${client}.person.idToken`,
    token({ email: "person@example.com" }),
  );
}

test("ログインは、新しいタブに引き継がない sessionStorage に持つ", async () => {
  vi.stubEnv("VITE_COGNITO_USER_POOL_ID", "ap-northeast-1_TestPool");
  vi.stubEnv("VITE_COGNITO_WEB_CLIENT_ID", "test-client");
  configureCognito();

  saveLogin(localStorage);
  expect(await getLoggedInUser()).toBeNull();

  saveLogin(sessionStorage);
  expect(await getLoggedInUser()).toEqual({ email: "person@example.com" });
});
