import { QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router";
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

createRoot(root).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <App />
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
);
