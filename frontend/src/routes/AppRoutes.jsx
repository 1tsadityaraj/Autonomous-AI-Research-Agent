import React from "react";
import { Route, Routes } from "react-router-dom";
import { DashboardLayout } from "@/components/layout/DashboardLayout";
import { DashboardPage } from "@/pages/DashboardPage";
import { NewResearchPage } from "@/pages/NewResearchPage";
import { ResearchDetailsPage } from "@/pages/ResearchDetailsPage";
import { ResearchHistoryPage } from "@/pages/ResearchHistoryPage";
import { PendingReviewsPage } from "@/pages/PendingReviewsPage";
import { ReviewDetailsPage } from "@/pages/ReviewDetailsPage";
import { ReportsPage } from "@/pages/ReportsPage";
import { AnalyticsPage } from "@/pages/AnalyticsPage";
import { SettingsPage } from "@/pages/SettingsPage";
import { NotFoundPage } from "@/pages/NotFoundPage";

export function AppRoutes() {
  return (
    <Routes>
      <Route element={<DashboardLayout />}>
        <Route path="/" element={<DashboardPage />} />
        <Route path="/research/new" element={<NewResearchPage />} />
        <Route path="/research/history" element={<ResearchHistoryPage />} />
        <Route path="/research/:sessionId" element={<ResearchDetailsPage />} />
        <Route path="/reviews" element={<PendingReviewsPage />} />
        <Route path="/reviews/:reviewId" element={<ReviewDetailsPage />} />
        <Route path="/reports" element={<ReportsPage />} />
        <Route path="/analytics" element={<AnalyticsPage />} />
        <Route path="/settings" element={<SettingsPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  );
}
