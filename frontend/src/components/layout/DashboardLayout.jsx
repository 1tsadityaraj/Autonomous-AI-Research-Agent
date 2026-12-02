import React, { useEffect, useState } from "react";
import { Outlet } from "react-router-dom";
import { Sidebar } from "@/components/layout/Sidebar";
import { TopNavbar } from "@/components/layout/TopNavbar";
import { useApp } from "@/context/AppContext";
import { listPendingReviews } from "@/services/reviewService";

export function DashboardLayout() {
  const { recentSessionIds } = useApp();
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [pendingReviewsCount, setPendingReviewsCount] = useState(0);

  useEffect(() => {
    let active = true;
    listPendingReviews(recentSessionIds)
      .then((res) => {
        if (active) setPendingReviewsCount(res.reviews?.length || 0);
      })
      .catch(() => {
        if (active) setPendingReviewsCount(0);
      });
    return () => {
      active = false;
    };
  }, [recentSessionIds]);

  return (
    <div className="flex min-h-screen bg-background text-foreground">
      <Sidebar
        collapsed={sidebarCollapsed}
        onToggleCollapse={() => setSidebarCollapsed((prev) => !prev)}
        mobileOpen={mobileNavOpen}
        onCloseMobile={() => setMobileNavOpen(false)}
        pendingReviewsCount={pendingReviewsCount}
      />
      <div className="flex min-w-0 flex-1 flex-col">
        <TopNavbar
          onOpenMobileNav={() => setMobileNavOpen(true)}
          pendingReviewsCount={pendingReviewsCount}
        />
        <main className="mx-auto w-full max-w-7xl flex-1 p-4 sm:p-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
