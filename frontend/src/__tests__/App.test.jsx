import React from "react";
import { describe, expect, it, vi, beforeEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import App from "@/App";
import { apiClient } from "@/services/api";

vi.mock("@/services/api", async (importOriginal) => {
  const actual = await importOriginal();
  return {
    ...actual,
    checkBackendHealth: vi.fn().mockResolvedValue({
      reachable: true,
      databaseConnected: true,
    }),
  };
});

const SAMPLE_SESSION_ID = "11111111-1111-1111-1111-111111111111";
const SAMPLE_REPORT_ID = "22222222-2222-2222-2222-222222222222";

function installMockApiRoutes({
  sessions = [],
  failDashboard = false,
  approveSucceeds = true,
} = {}) {
  vi.spyOn(apiClient, "get").mockImplementation(async (url) => {
    if (url === "/health") {
      return { data: { status: "healthy", application: "Autonomous AI Research Agent" } };
    }
    if (url === "/health/db") {
      return { data: { status: "healthy", database: "connected" } };
    }
    if (url === "/research/sessions") {
      if (failDashboard) {
        const err = new Error("Backend unavailable");
        err.normalized = { status: 503, message: "Backend unavailable", isNetworkError: true };
        throw err;
      }
      return {
        data: {
          total: sessions.length,
          page: 1,
          page_size: 12,
          summary: {
            total_sessions: sessions.length,
            active_sessions: 0,
            awaiting_approval_sessions: sessions.filter((s) => s.status === "awaiting_approval").length,
            completed_sessions: sessions.filter((s) => s.status === "completed").length,
            failed_sessions: 0,
          },
          sessions,
        },
      };
    }
    if (url === "/reviews/pending") {
      return {
        data: {
          total: 1,
          reviews: [
            {
              session_id: SAMPLE_SESSION_ID,
              title: "Frontier LLM Benchmarks",
              research_query: "Compare MoE vs dense LLM architectures",
              research_depth: "standard",
              status: "awaiting_approval",
              sources_count: 2,
              findings_count: 1,
              verified_claims_count: 2,
              latest_report: {
                id: SAMPLE_REPORT_ID,
                session_id: SAMPLE_SESSION_ID,
                title: "Frontier LLM Benchmarks",
                executive_summary: "Executive summary of verified findings.",
                version: 1,
                status: "awaiting_approval",
                pdf_available: true,
                created_at: "2026-12-03T10:00:00Z",
                updated_at: "2026-12-03T10:15:00Z",
              },
              review_count: 0,
              created_at: "2026-12-03T10:00:00Z",
              updated_at: "2026-12-03T10:15:00Z",
            },
          ],
        },
      };
    }
    if (url === `/agent/research/${SAMPLE_SESSION_ID}`) {
      return {
        data: {
          session_id: SAMPLE_SESSION_ID,
          title: "Frontier LLM Benchmarks",
          research_query: "Compare MoE vs dense LLM architectures",
          research_depth: "standard",
          status: "awaiting_approval",
          current_stage: "awaiting_approval",
          completed_tasks: 2,
          total_tasks: 2,
          progress_percent: 100,
          sources_count: 2,
          findings_count: 1,
          verified_claims_count: 2,
          has_draft_report: true,
          approval_status: "awaiting_approval",
          latest_report_id: SAMPLE_REPORT_ID,
          latest_report_version: 1,
          latest_report_status: "awaiting_approval",
          executive_summary: "Executive summary of verified findings.",
        },
      };
    }
    if (url === `/research/${SAMPLE_SESSION_ID}/tasks`) {
      return {
        data: {
          session_id: SAMPLE_SESSION_ID,
          total_tasks: 1,
          tasks: [
            {
              id: "t-1",
              task_order: 1,
              title: "Architecture Scaling Analysis",
              description: "Compare inference efficiency.",
              status: "completed",
              assigned_agent: "web_researcher",
              created_at: "2026-12-03T10:01:00Z",
              completed_at: "2026-12-03T10:02:00Z",
            },
          ],
        },
      };
    }
    if (url === `/research/${SAMPLE_SESSION_ID}/findings`) {
      return { data: { session_id: SAMPLE_SESSION_ID, total_findings: 0, findings: [] } };
    }
    if (url === `/research/${SAMPLE_SESSION_ID}/executions`) {
      return { data: { session_id: SAMPLE_SESSION_ID, total_executions: 0, executions: [] } };
    }
    if (url === `/research/${SAMPLE_SESSION_ID}/sources`) {
      return {
        data: {
          session_id: SAMPLE_SESSION_ID,
          total_sources: 1,
          sources: [
            {
              id: "src-1",
              citation_number: 1,
              title: "Sparse MoE Technical Report",
              url: "https://arxiv.org/abs/2601.00001",
              domain: "arxiv.org",
              publisher: "arXiv",
              source_type: "academic",
              credibility_status: "high_evidence",
              is_accessible: true,
              has_extracted_content: true,
            },
          ],
        },
      };
    }
    if (url === `/research/${SAMPLE_SESSION_ID}/verification`) {
      return {
        data: {
          session_id: SAMPLE_SESSION_ID,
          summary: {
            total_claims_extracted: 1,
            supported_claims: 1,
            partially_supported_claims: 0,
            contradicted_claims: 0,
            insufficient_evidence_claims: 0,
            unverified_claims: 0,
            independent_source_count: 1,
            citation_coverage_percentage: 100.0,
          },
          claims: [
            {
              id: "clm-1",
              claim_text: "Sparse routing lowers active FLOPs per token.",
              verification_status: "supported",
              confidence_score: 0.92,
              supporting_evidence: [{ citation_number: 1, excerpt: "Confirmed benchmark." }],
              contradicting_evidence: [],
              independent_source_count: 1,
            },
          ],
        },
      };
    }
    if (url === `/research/${SAMPLE_SESSION_ID}/citations`) {
      return { data: { session_id: SAMPLE_SESSION_ID, total_citations: 0, citations: [] } };
    }
    if (url === `/reports/${SAMPLE_SESSION_ID}/history`) {
      return { data: { session_id: SAMPLE_SESSION_ID, total_versions: 0, reports: [] } };
    }
    if (url === `/reviews/${SAMPLE_SESSION_ID}`) {
      return {
        data: {
          session_id: SAMPLE_SESSION_ID,
          title: "Frontier LLM Benchmarks",
          research_query: "Compare MoE vs dense LLM architectures",
          research_depth: "standard",
          session_status: approveSucceeds ? "awaiting_approval" : "completed",
          sources_count: 2,
          latest_report: {
            id: SAMPLE_REPORT_ID,
            session_id: SAMPLE_SESSION_ID,
            title: "Frontier LLM Benchmarks",
            executive_summary: "Executive summary of verified findings.",
            version: 1,
            status: "awaiting_approval",
            pdf_available: true,
            created_at: "2026-12-03T10:00:00Z",
            updated_at: "2026-12-03T10:15:00Z",
          },
          verification_summary: {
            total_claims_extracted: 1,
            supported_claims: 1,
            partially_supported_claims: 0,
            contradicted_claims: 0,
            insufficient_evidence_claims: 0,
            unverified_claims: 0,
            independent_source_count: 1,
            citation_coverage_percentage: 100.0,
          },
          review_history: [],
          created_at: "2026-12-03T10:00:00Z",
          updated_at: "2026-12-03T10:15:00Z",
        },
      };
    }
    if (url === "/reports") {
      return {
        data: {
          total: 1,
          page: 1,
          page_size: 50,
          reports: [
            {
              id: SAMPLE_REPORT_ID,
              session_id: SAMPLE_SESSION_ID,
              title: "Frontier LLM Benchmarks",
              executive_summary: "Executive summary of verified findings.",
              version: 1,
              status: "awaiting_approval",
              pdf_available: true,
              created_at: "2026-12-03T10:00:00Z",
              updated_at: "2026-12-03T10:15:00Z",
            },
          ],
        },
      };
    }
    if (url === `/reports/${SAMPLE_REPORT_ID}/download`) {
      return {
        data: new Uint8Array([37, 80, 68, 70]),
        headers: { "content-disposition": 'attachment; filename="frontier-v1.pdf"' },
      };
    }
    return { data: {} };
  });

  vi.spyOn(apiClient, "post").mockImplementation(async (url) => {
    if (url === "/agent/research") {
      return {
        data: {
          session_id: SAMPLE_SESSION_ID,
          status: "pending",
          research_depth: "standard",
          message: "Autonomous research workflow started.",
        },
      };
    }
    if (url === `/reviews/${SAMPLE_SESSION_ID}/approve`) {
      return {
        data: {
          review_id: "rev-1",
          session_id: SAMPLE_SESSION_ID,
          report_id: SAMPLE_REPORT_ID,
          decision: "approved",
          session_status: "completed",
          report_status: "approved",
          message: "Research report approved and session marked completed.",
          created_at: "2026-12-03T10:20:00Z",
        },
      };
    }
    return { data: {} };
  });
}

describe("Autonomous AI Research Agent Frontend Integration", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    window.history.pushState({}, "", "/");
    document.documentElement.classList.remove("dark");
  });

  it("renders dashboard error state cleanly when backend sessions API fails", async () => {
    installMockApiRoutes({ failDashboard: true });
    render(<App />);

    expect(await screen.findByText(/Unable to load live research sessions/i)).toBeInTheDocument();
    expect(screen.getByText(/Backend unavailable/i)).toBeInTheDocument();
  });

  it("supports theme switching and responsive mobile drawer navigation", async () => {
    installMockApiRoutes();
    const user = userEvent.setup();
    render(<App />);

    await screen.findByText(/Research Workspace/i);

    const themeBtn = screen.getByRole("button", { name: /Switch to dark mode/i });
    await user.click(themeBtn);
    expect(document.documentElement.classList.contains("dark")).toBe(true);

    await user.click(screen.getByRole("button", { name: /Switch to light mode/i }));
    expect(document.documentElement.classList.contains("dark")).toBe(false);

    await user.click(screen.getByRole("button", { name: /Open navigation menu/i }));
    expect(screen.getByRole("button", { name: /Close navigation/i })).toBeInTheDocument();
  });

  it("validates New Research form and submits to navigate to live progress & evidence tabs", async () => {
    installMockApiRoutes();
    const user = userEvent.setup();
    render(<App />);

    await screen.findByText(/Research Workspace/i);
    await user.click(screen.getAllByRole("link", { name: /New Research/i })[0]);

    // Validation error on empty query
    await user.click(screen.getByRole("button", { name: /Start Research Session/i }));
    expect(
      await screen.findByText(/Research query must be at least 10 characters/i)
    ).toBeInTheDocument();

    // Fill valid research brief and submit
    await user.type(
      screen.getByLabelText(/Research Query/i),
      "Compare Mixture-of-Experts and dense transformer architectures."
    );
    await user.click(screen.getByRole("button", { name: /Start Research Session/i }));

    // Arrives at ResearchDetailsPage with progress tracker and tabs
    expect(await screen.findByText(/Autonomous Pipeline Progress/i)).toBeInTheDocument();
    await user.click(screen.getByRole("tab", { name: /Sources/i }));
    expect(await screen.findByText(/Sparse MoE Technical Report/i)).toBeInTheDocument();

    await user.click(screen.getByRole("tab", { name: /Verified Claims/i }));
    expect(
      await screen.findByText(/Sparse routing lowers active FLOPs per token\./i)
    ).toBeInTheDocument();
  });

  it("enforces review comment validation and executes human approval & PDF download", async () => {
    installMockApiRoutes();
    const user = userEvent.setup();
    render(<App />);

    await screen.findByText(/Research Workspace/i);

    // Visit Reports page & trigger PDF download
    await user.click(screen.getAllByRole("link", { name: /Reports/i })[0]);
    expect(await screen.findByText(/Frontier LLM Benchmarks/i)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /Download PDF/i }));
    await waitFor(() => {
      expect(apiClient.get).toHaveBeenCalledWith(
        `/reports/${SAMPLE_REPORT_ID}/download`,
        expect.objectContaining({ responseType: "blob" })
      );
    });

    // Visit Pending Reviews -> Review Details
    await user.click(screen.getAllByRole("link", { name: /Pending Reviews/i })[0]);
    await user.click(await screen.findByRole("link", { name: /Open Review Decision/i }));
    expect(await screen.findByText(/Reviewer Decision Panel/i)).toBeInTheDocument();

    // Request Revision without comment -> shows validation message
    await user.click(screen.getByRole("button", { name: /Request Revision/i }));
    expect(
      await screen.findByText(/Reviewer comments of at least 5 characters are required/i)
    ).toBeInTheDocument();

    // Approve report via confirmation dialog
    await user.click(screen.getByRole("button", { name: /Approve Report/i }));
    await user.click(await screen.findByRole("button", { name: /Confirm Approval/i }));
    await waitFor(() => {
      expect(apiClient.post).toHaveBeenCalledWith(
        `/reviews/${SAMPLE_SESSION_ID}/approve`,
        expect.any(Object)
      );
    });
  });
});
