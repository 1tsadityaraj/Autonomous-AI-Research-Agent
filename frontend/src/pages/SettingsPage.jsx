import React, { useState } from "react";
import { Check, RefreshCw, ShieldAlert } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { useApp } from "@/context/AppContext";
import { useTheme } from "@/context/ThemeContext";
import { RESEARCH_DEPTH_OPTIONS } from "@/constants/research";
import { API_BASE_URL } from "@/services/api";

export function SettingsPage() {
  const { theme, setTheme } = useTheme();
  const { preferences, updatePreferences, resetPreferences, backendStatus, refreshHealth } =
    useApp();
  const [savedNotice, setSavedNotice] = useState(false);

  const handleSave = (e) => {
    e.preventDefault();
    setSavedNotice(true);
    setTimeout(() => setSavedNotice(false), 3000);
  };

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-foreground">Workspace Settings</h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Configure appearance, default research depth, polling cadence, and local reviewer profile.
        </p>
      </div>

      <form onSubmit={handleSave} className="space-y-6">
        {/* Profile Placeholder */}
        <Card>
          <CardHeader>
            <CardTitle>Reviewer Profile (Local Workspace Placeholder)</CardTitle>
            <CardDescription>
              Authentication is not yet enabled on the backend; profile fields persist locally in your browser.
            </CardDescription>
          </CardHeader>
          <CardContent className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <label htmlFor="reviewerName" className="text-sm font-medium">
                Reviewer Display Name
              </label>
              <Input
                id="reviewerName"
                value={preferences.reviewerName}
                onChange={(e) => updatePreferences({ reviewerName: e.target.value })}
              />
            </div>
            <div className="space-y-1.5">
              <label htmlFor="reviewerRole" className="text-sm font-medium">
                Role Label
              </label>
              <Input
                id="reviewerRole"
                value={preferences.reviewerRole}
                onChange={(e) => updatePreferences({ reviewerRole: e.target.value })}
              />
            </div>
          </CardContent>
        </Card>

        {/* Theme & Appearance */}
        <Card>
          <CardHeader>
            <CardTitle>Appearance & Density</CardTitle>
            <CardDescription>Switch between light research paper mode and dark studio mode.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex items-center justify-between rounded-lg border border-border px-4 py-3">
              <div>
                <p className="text-sm font-medium">Dark Mode</p>
                <p className="text-xs text-muted-foreground">
                  Default is Clean Light; toggle for dark theme.
                </p>
              </div>
              <Switch
                checked={theme === "dark"}
                onCheckedChange={(checked) => setTheme(checked ? "dark" : "light")}
                aria-label="Toggle dark mode"
              />
            </div>

            <div className="flex items-center justify-between rounded-lg border border-border px-4 py-3">
              <div>
                <p className="text-sm font-medium">Compact List Spacing</p>
                <p className="text-xs text-muted-foreground">
                  Reduce card padding in dense research tables.
                </p>
              </div>
              <Switch
                checked={preferences.compactTables}
                onCheckedChange={(checked) => updatePreferences({ compactTables: checked })}
                aria-label="Toggle compact spacing"
              />
            </div>
          </CardContent>
        </Card>

        {/* Research Defaults */}
        <Card>
          <CardHeader>
            <CardTitle>Default Research Parameters</CardTitle>
            <CardDescription>Pre-fill defaults when starting a new autonomous session.</CardDescription>
          </CardHeader>
          <CardContent className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <label htmlFor="defaultDepth" className="text-sm font-medium">
                Default Research Depth
              </label>
              <Select
                id="defaultDepth"
                value={preferences.defaultDepth}
                onChange={(e) => updatePreferences({ defaultDepth: e.target.value })}
              >
                {RESEARCH_DEPTH_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </Select>
            </div>
            <div className="space-y-1.5">
              <label htmlFor="pollingInterval" className="text-sm font-medium">
                Live Status Polling Interval
              </label>
              <Select
                id="pollingInterval"
                value={String(preferences.pollingIntervalMs)}
                onChange={(e) =>
                  updatePreferences({ pollingIntervalMs: Number(e.target.value) })
                }
              >
                <option value="2000">Every 2 seconds</option>
                <option value="4000">Every 4 seconds</option>
                <option value="8000">Every 8 seconds</option>
              </Select>
            </div>
          </CardContent>
        </Card>

        {/* Notifications */}
        <Card>
          <CardHeader>
            <CardTitle>Notification Preferences</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            <div className="flex items-center justify-between rounded-lg border border-border px-4 py-3">
              <span className="text-sm">Alert when session pauses for human approval</span>
              <Switch
                checked={preferences.notifyOnApproval}
                onCheckedChange={(checked) => updatePreferences({ notifyOnApproval: checked })}
              />
            </div>
            <div className="flex items-center justify-between rounded-lg border border-border px-4 py-3">
              <span className="text-sm">Alert when PDF report generation finishes</span>
              <Switch
                checked={preferences.notifyOnCompletion}
                onCheckedChange={(checked) => updatePreferences({ notifyOnCompletion: checked })}
              />
            </div>
          </CardContent>
        </Card>

        {/* Backend Endpoint Info (no secrets) */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <ShieldAlert className="h-4 w-4 text-primary" />
              Backend API Connection
            </CardTitle>
            <CardDescription>
              API keys (Gemini, Tavily) and PostgreSQL credentials remain strictly server-side.
            </CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div className="text-xs">
              <p className="font-mono text-foreground">{API_BASE_URL}</p>
              <p className="mt-1 text-muted-foreground">
                Status: {backendStatus.reachable ? "API Reachable" : "API Offline"} • Database:{" "}
                {backendStatus.databaseConnected ? "Connected" : "Unavailable"}
              </p>
            </div>
            <Button type="button" variant="outline" size="sm" onClick={refreshHealth}>
              <RefreshCw className="h-3.5 w-3.5" />
              Test Backend Health
            </Button>
          </CardContent>
        </Card>

        <div className="flex flex-wrap items-center justify-between gap-3">
          <Button type="button" variant="outline" onClick={resetPreferences}>
            Reset Defaults
          </Button>
          <div className="flex items-center gap-3">
            {savedNotice ? (
              <span className="inline-flex items-center gap-1 text-xs font-medium text-emerald-600">
                <Check className="h-3.5 w-3.5" />
                Preferences saved locally
              </span>
            ) : null}
            <Button type="submit">Save Preferences</Button>
          </div>
        </div>
      </form>
    </div>
  );
}
