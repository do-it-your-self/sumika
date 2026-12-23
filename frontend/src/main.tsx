import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { lazy, StrictMode, Suspense } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Route, Routes } from "react-router";
import "./index.css";
import { HomePage } from "./pages/HomePage";

// 3D を描く部品は大きいので、内見の画面を開くときに読み込む
const ViewingPage = lazy(() => import("./pages/ViewingPage"));

const root = document.getElementById("root");
if (!root) throw new Error("index.html に #root がありません");

createRoot(root).render(
  <StrictMode>
    <QueryClientProvider client={new QueryClient()}>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route
            path="/viewing"
            element={
              <Suspense fallback={<div className="h-dvh bg-background" />}>
                <ViewingPage />
              </Suspense>
            }
          />
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
);
