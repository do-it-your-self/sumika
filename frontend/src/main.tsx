import { QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { createBrowserRouter } from "react-router";
import { RouterProvider } from "react-router/dom";
import "./index.css";
import { App } from "./App";
import {
  configureCognito,
  onLoginChangedInAnotherTab,
} from "./authentication/cognito";
import { updateLoggedInUser } from "./authentication/logged-in-user";
import { sendAccessToken } from "./authentication/send-access-token";
import { createQueryClient } from "./query-client";

const root = document.getElementById("root");
if (!root) throw new Error("index.html に #root がありません");

const queryClient = createQueryClient();
configureCognito();
sendAccessToken(queryClient);
onLoginChangedInAnotherTab(() => void updateLoggedInUser(queryClient));

// 画面の一覧は App に置く。ここでは、移る前に確かめる仕組み（useBlocker）が使える形で包む
const router = createBrowserRouter([{ path: "*", element: <App /> }]);

createRoot(root).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>
  </StrictMode>,
);
