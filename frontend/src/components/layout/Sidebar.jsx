import React from "react";
import { NavLink } from "react-router-dom";
import {
  BarChart3,
  Bot,
  CheckSquare,
  ChevronLeft,
  ChevronRight,
  FileText,
  History,
  LayoutDashboard,
  PlusCircle,
  Settings,
  X,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/utils/cn";

export const NAV_ITEMS = [
  { label: "Dashboard", path: "/", icon: LayoutDashboard, exact: true },
  { label: "New Research", path: "/research/new", icon: PlusCircle },
  { label: "Research History", path: "/research/history", icon: History },
  { label: "Pending Reviews", path: "/reviews", icon: CheckSquare, badgeKey: "pendingReviews" },
  { label: "Reports", path: "/reports", icon: FileText },
  { label: "Analytics", path: "/analytics", icon: BarChart3 },
  { label: "Settings", path: "/settings", icon: Settings },
];

export function Sidebar({
  collapsed,
  onToggleCollapse,
  mobileOpen,
  onCloseMobile,
  pendingReviewsCount = 0,
}) {
  const renderNavContent = (isMobileDrawer) => (
    <div className="flex h-full flex-col justify-between">
      <div>
        {/* Brand header */}
        <div className="flex h-16 items-center justify-between border-b border-border px-4">
          <div className="flex items-center gap-2.5 overflow-hidden">
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-primary text-primary-foreground shadow-sm">
              <Bot className="h-5 w-5" />
            </div>
            {!collapsed && (
              <div className="min-w-0">
                <p className="truncate text-sm font-semibold tracking-tight text-foreground">
                  ResearchFlow AI
                </p>
                <p className="truncate text-[11px] text-muted-foreground">
                  Autonomous Research
                </p>
              </div>
            )}
          </div>
          {isMobileDrawer ? (
            <button
              type="button"
              onClick={onCloseMobile}
              className="rounded-lg p-1.5 text-muted-foreground hover:bg-accent lg:hidden"
              aria-label="Close navigation"
            >
              <X className="h-4 w-4" />
            </button>
          ) : null}
        </div>

        {/* Navigation links */}
        <nav className="space-y-1 p-3" aria-label="Primary Navigation">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const showBadge = item.badgeKey === "pendingReviews" && pendingReviewsCount > 0;
            return (
              <NavLink
                key={item.path}
                to={item.path}
                end={item.exact}
                onClick={onCloseMobile}
                className={({ isActive }) =>
                  cn(
                    "group flex items-center justify-between rounded-lg px-3 py-2.5 text-sm font-medium transition-colors",
                    isActive
                      ? "bg-primary/10 text-primary"
                      : "text-muted-foreground hover:bg-accent hover:text-foreground",
                    collapsed && "justify-center px-2"
                  )
                }
                title={collapsed ? item.label : undefined}
              >
                <span className="flex items-center gap-3 overflow-hidden">
                  <Icon className="h-4 w-4 shrink-0" />
                  {!collapsed && <span className="truncate">{item.label}</span>}
                </span>
                {!collapsed && showBadge ? (
                  <Badge variant="warning" className="px-1.5 py-0 text-[11px]">
                    {pendingReviewsCount}
                  </Badge>
                ) : null}
              </NavLink>
            );
          })}
        </nav>
      </div>

      {/* Bottom status / collapse control */}
      <div className="border-t border-border p-3">
        {!collapsed && (
          <div className="mb-3 rounded-lg bg-muted/60 px-3 py-2.5 text-xs">
            <p className="font-medium text-foreground">Multi-Agent Engine</p>
            <p className="mt-0.5 text-muted-foreground">LangGraph + Gemini + Tavily</p>
          </div>
        )}
        <button
          type="button"
          onClick={onToggleCollapse}
          className="hidden w-full items-center justify-center gap-2 rounded-lg border border-border bg-background py-2 text-xs font-medium text-muted-foreground transition-colors hover:bg-accent hover:text-foreground lg:flex"
          aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
        >
          {collapsed ? (
            <ChevronRight className="h-4 w-4" />
          ) : (
            <>
              <ChevronLeft className="h-4 w-4" />
              <span>Collapse Sidebar</span>
            </>
          )}
        </button>
      </div>
    </div>
  );

  return (
    <>
      {/* Desktop fixed/sticky sidebar */}
      <aside
        className={cn(
          "hidden shrink-0 border-r border-border bg-card transition-all duration-200 lg:block",
          collapsed ? "w-[72px]" : "w-64"
        )}
      >
        {renderNavContent(false)}
      </aside>

      {/* Mobile slide-over drawer */}
      {mobileOpen ? (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-slate-950/60 backdrop-blur-xs"
            onClick={onCloseMobile}
            aria-hidden="true"
          />
          <aside className="relative z-10 w-64 border-r border-border bg-card shadow-xl">
            {renderNavContent(true)}
          </aside>
        </div>
      ) : null}
    </>
  );
}
