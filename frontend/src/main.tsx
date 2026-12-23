import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router";
import "./index.css";
import { App } from "./App";
import { configureCognito } from "./authentication/cognito";
import { sendAccessToken } from "./authentication/send-access-token";

const root = document.getElementById("root");
if (!root) throw new Error("index.html に #root がありません");

const queryClient = new QueryClient();
configureCognito();
sendAccessToken(queryClient);

createRoot(root).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <App />
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
);
