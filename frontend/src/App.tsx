import { Route, Routes } from "react-router";
import { RequireCompany } from "./authentication/RequireCompany";
import { RequireLogin } from "./authentication/RequireLogin";
import { SkipIfLoggedIn } from "./authentication/SkipIfLoggedIn";
import { CompanyLayout } from "./pages/CompanyLayout";
import { CompanyPage } from "./pages/CompanyPage";
import { HomePage } from "./pages/HomePage";
import { LoginPage } from "./pages/LoginPage";
import { NewPropertyPage } from "./pages/NewPropertyPage";
import { NotFoundPage } from "./pages/NotFoundPage";
import { ResetPasswordPage } from "./pages/ResetPasswordPage";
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
        <Route path="/reset-password" element={<ResetPasswordPage />} />
      </Route>
      {/* ログインした人だけが使える画面は、この中に置く */}
      <Route element={<RequireLogin />}>
        <Route
          path="/properties/:propertyId/viewing"
          element={<ViewingPage />}
        />
        {/* 不動産会社だけが使える画面は、この中に置く */}
        <Route element={<RequireCompany />}>
          <Route path="/company" element={<CompanyLayout />}>
            <Route index element={<CompanyPage />} />
            <Route path="properties/new" element={<NewPropertyPage />} />
          </Route>
        </Route>
      </Route>
      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  );
}
