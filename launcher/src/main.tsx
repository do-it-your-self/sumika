import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import "./index.css";

declare module "@tanstack/react-query" {
  interface Register {
    // Rust の処理が失敗すると、理由の文がそのまま届く
    defaultError: string;
  }
}

const root = document.getElementById("root");
if (!root) throw new Error("index.html に #root がありません");

// 相手はこの PC の中の処理なので、ネットワークが切れていても呼ぶ
const queryClient = new QueryClient({
  defaultOptions: {
    queries: { networkMode: "always", retry: false },
    mutations: { networkMode: "always" },
  },
});

createRoot(root).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <App />
    </QueryClientProvider>
  </StrictMode>,
);
