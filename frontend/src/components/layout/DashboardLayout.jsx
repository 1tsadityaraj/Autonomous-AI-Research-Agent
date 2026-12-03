import React from "react";
import { Outlet } from "react-router-dom";
import { Sidebar } from "@/components/layout/Sidebar";
import { TopNavbar } from "@/components/layout/TopNavbar";
import { useApp } from "@/context/AppContext";

export function DashboardLayout() {
  const { pendingReviewsCount } = useApp();
  const [sidebarCollapsed, setSidebarCollapsed] = React.useState(false);
  const [mobileNavOpen, setMobileNavOpen] = React.useState(false);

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
