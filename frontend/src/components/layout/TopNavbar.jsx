import React from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  Bell,
  CheckCircle2,
  Menu,
  Moon,
  Plus,
  Search,
  Sun,
  User,
  Wifi,
  WifiOff,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Input } from "@/components/ui/input";
import { useApp } from "@/context/AppContext";
import { useTheme } from "@/context/ThemeContext";

export function TopNavbar({ onOpenMobileNav, pendingReviewsCount = 0 }) {
  const navigate = useNavigate();
  const { theme, toggleTheme } = useTheme();
  const { globalSearchQuery, setGlobalSearchQuery, backendStatus, preferences } = useApp();

  const handleSearchSubmit = (e) => {
    e.preventDefault();
    navigate("/research/history");
  };

  return (
    <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-3 border-b border-border bg-background/90 px-4 backdrop-blur-md sm:px-6">
      <div className="flex flex-1 items-center gap-3">
        <button
          type="button"
          onClick={onOpenMobileNav}
          className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-border bg-card text-muted-foreground hover:text-foreground lg:hidden"
          aria-label="Open navigation menu"
        >
          <Menu className="h-4 w-4" />
        </button>

        <form onSubmit={handleSearchSubmit} className="relative w-full max-w-md">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-muted-foreground" />
          <Input
            type="search"
            value={globalSearchQuery}
            onChange={(e) => setGlobalSearchQuery(e.target.value)}
            placeholder="Search research sessions, topics, or claims..."
            className="pl-9"
            aria-label="Global research search"
          />
        </form>
      </div>

      <div className="flex items-center gap-2">
        {/* Backend connection indicator */}
        <div
          className="hidden items-center gap-1.5 rounded-full border border-border bg-card px-2.5 py-1 text-xs md:flex"
          title={
            backendStatus.reachable
              ? `Backend online (${backendStatus.databaseConnected ? "DB connected" : "DB unavailable"})`
              : "Backend offline — demo fallback active when enabled"
          }
        >
          {backendStatus.reachable ? (
            <>
              <Wifi className="h-3.5 w-3.5 text-emerald-500" />
              <span className="text-muted-foreground">API Online</span>
            </>
          ) : (
            <>
              <WifiOff className="h-3.5 w-3.5 text-amber-500" />
              <span className="text-muted-foreground">Demo Mode</span>
            </>
          )}
        </div>

        <Button asChild size="sm" className="hidden sm:inline-flex">
          <Link to="/research/new">
            <Plus className="h-4 w-4" />
            New Research
          </Link>
        </Button>

        {/* Theme toggle */}
        <Button
          type="button"
          variant="outline"
          size="icon"
          onClick={toggleTheme}
          aria-label={theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}
          title={theme === "dark" ? "Light mode" : "Dark mode"}
        >
          {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
        </Button>

        {/* Notifications */}
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button type="button" variant="outline" size="icon" aria-label="Notifications">
              <div className="relative">
                <Bell className="h-4 w-4" />
                {pendingReviewsCount > 0 ? (
                  <span className="absolute -right-1 -top-1 h-2 w-2 rounded-full bg-amber-500" />
                ) : null}
              </div>
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end" className="w-72">
            <DropdownMenuLabel>Workspace Alerts</DropdownMenuLabel>
            <DropdownMenuSeparator />
            {pendingReviewsCount > 0 ? (
              <DropdownMenuItem onClick={() => navigate("/reviews")}>
                <CheckCircle2 className="h-4 w-4 text-amber-500" />
                <span>{pendingReviewsCount} report(s) awaiting human review</span>
              </DropdownMenuItem>
            ) : (
              <div className="px-3 py-3 text-xs text-muted-foreground">
                No urgent review items right now.
              </div>
            )}
            <DropdownMenuSeparator />
            <div className="px-3 py-2 text-[11px] text-muted-foreground">
              Live notification feed syncs when backend push events are enabled.
            </div>
          </DropdownMenuContent>
        </DropdownMenu>

        {/* User menu placeholder */}
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button type="button" variant="outline" size="sm" className="gap-2">
              <User className="h-4 w-4" />
              <span className="hidden md:inline">{preferences.reviewerName}</span>
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end">
            <DropdownMenuLabel>
              <p className="text-sm font-medium text-foreground">{preferences.reviewerName}</p>
              <p className="text-xs font-normal text-muted-foreground">
                {preferences.reviewerRole} (Local Profile)
              </p>
            </DropdownMenuLabel>
            <DropdownMenuSeparator />
            <DropdownMenuItem onClick={() => navigate("/settings")}>
              Workspace Settings
            </DropdownMenuItem>
            <DropdownMenuItem onClick={() => navigate("/reviews")}>
              Review Queue
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </div>
    </header>
  );
}
