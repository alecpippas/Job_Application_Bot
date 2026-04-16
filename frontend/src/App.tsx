import { Route, Routes } from "react-router-dom";
import { AppLayout } from "./layout/AppLayout";
import { AnswerBankPage } from "./pages/AnswerBankPage";
import { ApplicationDetailPage } from "./pages/ApplicationDetailPage";
import { ApplicationsPage } from "./pages/ApplicationsPage";
import { CoverLettersPage } from "./pages/CoverLettersPage";
import { DiscoveryPage } from "./pages/DiscoveryPage";
import { JobsPage } from "./pages/JobsPage";
import { ManualTasksPage } from "./pages/ManualTasksPage";
import { OverviewPage } from "./pages/OverviewPage";
import { PreferencesPage } from "./pages/PreferencesPage";
import { ProfilePage } from "./pages/ProfilePage";
import { ResumesPage } from "./pages/ResumesPage";
import { RunDetailPage } from "./pages/RunDetailPage";
import { RunsPage } from "./pages/RunsPage";

export default function App() {
  return (
    <Routes>
      <Route element={<AppLayout />}>
        <Route index element={<OverviewPage />} />
        <Route path="profile" element={<ProfilePage />} />
        <Route path="preferences" element={<PreferencesPage />} />
        <Route path="resumes" element={<ResumesPage />} />
        <Route path="answer-bank" element={<AnswerBankPage />} />
        <Route path="cover-letters" element={<CoverLettersPage />} />
        <Route path="discovery" element={<DiscoveryPage />} />
        <Route path="jobs" element={<JobsPage />} />
        <Route path="applications" element={<ApplicationsPage />} />
        <Route path="applications/:applicationId" element={<ApplicationDetailPage />} />
        <Route path="runs" element={<RunsPage />} />
        <Route path="runs/:runId" element={<RunDetailPage />} />
        <Route path="manual-tasks" element={<ManualTasksPage />} />
      </Route>
    </Routes>
  );
}
