import { Route, Routes } from "react-router";
import { RequireLogin } from "./authentication/RequireLogin";
import { SkipIfLoggedIn } from "./authentication/SkipIfLoggedIn";
import { HomePage } from "./pages/HomePage";
import { LoginPage } from "./pages/LoginPage";
import { SignUpPage } from "./pages/SignUpPage";
import { ViewingPage } from "./pages/ViewingPage";

/** 画面の一覧。 */
export function App() {
  return (
    <Routes>
      <Route path="/" element={<HomePage />} />
      <Route element={<SkipIfLoggedIn />}>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/signup" element={<SignUpPage />} />
      </Route>
      {/* ログインした人だけが使える画面は、この中に置く */}
      <Route element={<RequireLogin />}>
        <Route path="/viewing" element={<ViewingPage />} />
      </Route>
    </Routes>
  );
}
