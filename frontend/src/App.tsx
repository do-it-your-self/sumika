import { Route, Routes } from "react-router";
import { RequireCompany } from "./authentication/RequireCompany";
import { RequireLogin } from "./authentication/RequireLogin";
import { SkipIfLoggedIn } from "./authentication/SkipIfLoggedIn";
import { HomeLayout } from "./home/HomeLayout";
import { CompanyLayout } from "./pages/CompanyLayout";
import { CompanyPage } from "./pages/CompanyPage";
import { ConversationPage } from "./pages/ConversationPage";
import { ConversationsPage } from "./pages/ConversationsPage";
import { EditDocumentPage } from "./pages/EditDocumentPage";
import { FloorPlansPage } from "./pages/FloorPlansPage";
import { HomePage } from "./pages/HomePage";
import { LoginPage } from "./pages/LoginPage";
import { MemosPage } from "./pages/MemosPage";
import { NewDocumentPage } from "./pages/NewDocumentPage";
import { NewPropertyPage } from "./pages/NewPropertyPage";
import { NotFoundPage } from "./pages/NotFoundPage";
import { PropertyDocumentsPage } from "./pages/PropertyDocumentsPage";
import { ResetPasswordPage } from "./pages/ResetPasswordPage";
import { RoomsPage } from "./pages/RoomsPage";
import { SecurityNotesPage } from "./pages/SecurityNotesPage";
import { SignUpPage } from "./pages/SignUpPage";
import { ViewingPage } from "./pages/ViewingPage";
import { WalkAreaPage } from "./pages/WalkAreaPage";

/** 画面の一覧。 */
export function App() {
  return (
    <Routes>
      {/* ホームのメニューから開く画面は、この中に置く */}
      <Route element={<HomeLayout />}>
        <Route path="/" element={<HomePage />} />
        <Route element={<RequireLogin />}>
          <Route path="/conversations" element={<ConversationsPage />}>
            <Route index element={null} />
            <Route path=":conversationId" element={<ConversationPage />} />
          </Route>
          <Route path="/memos" element={<MemosPage />} />
          <Route element={<RequireCompany />}>
            <Route path="/properties/new" element={<NewPropertyPage />} />
          </Route>
        </Route>
      </Route>
      <Route element={<SkipIfLoggedIn />}>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/signup" element={<SignUpPage />} />
        <Route path="/reset-password" element={<ResetPasswordPage />} />
      </Route>
      {/* そのほかの、ログインした人だけが使える画面は、この中に置く */}
      <Route element={<RequireLogin />}>
        <Route
          path="/properties/:propertyId/viewing"
          element={<ViewingPage />}
        />
        {/* 会社の管理画面 */}
        <Route element={<RequireCompany />}>
          <Route path="/company" element={<CompanyLayout />}>
            <Route index element={<CompanyPage />} />
            <Route
              path="properties/:propertyId/walk-area"
              element={<WalkAreaPage />}
            />
            <Route
              path="properties/:propertyId/rooms"
              element={<RoomsPage />}
            />
            <Route
              path="properties/:propertyId/floor-plans"
              element={<FloorPlansPage />}
            />
            <Route
              path="properties/:propertyId/security"
              element={<SecurityNotesPage />}
            />
            <Route path="properties/:propertyId/documents">
              <Route index element={<PropertyDocumentsPage />} />
              <Route path="new" element={<NewDocumentPage />} />
              <Route path=":documentId" element={<EditDocumentPage />} />
            </Route>
          </Route>
        </Route>
      </Route>
      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  );
}
