import { fetchAuthSession } from "aws-amplify/auth";
import { beforeEach, expect, test, vi } from "vitest";
import { getCurrentUser, getHealth } from "../../src/api";
import { client } from "../../src/api/client.gen";
import { loggedInUserOptions } from "../../src/authentication/logged-in-user";
import { sendAccessToken } from "../../src/authentication/send-access-token";
import { createQueryClient } from "../../src/query-client";

vi.mock("aws-amplify/auth");

const queryClient = createQueryClient();
const requests: Request[] = [];

beforeEach(() => {
  requests.length = 0;
  queryClient.setQueryData(loggedInUserOptions.queryKey, {
    email: "person@example.com",
    isCompany: false,
  });
  client.setConfig({
    baseUrl: "http://localhost",
    fetch: async (request) => {
      requests.push(request as Request);
      return Response.json({});
    },
  });
  sendAccessToken(queryClient);
});

test("ログインが要る API にだけ、アクセストークンを付ける", async () => {
  vi.mocked(fetchAuthSession).mockResolvedValue({
    tokens: { accessToken: { payload: {}, toString: () => "access-token" } },
  });

  await getCurrentUser();
  await getHealth();

  expect(
    requests.map((request) => request.headers.get("Authorization")),
  ).toEqual(["Bearer access-token", null]);
});

test("ログインの期限が切れていたら、画面もログインしていない状態にする", async () => {
  vi.mocked(fetchAuthSession).mockResolvedValue({});

  await getCurrentUser();

  expect(queryClient.getQueryData(loggedInUserOptions.queryKey)).toBeNull();
});
