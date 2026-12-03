# Frontend–Backend API Integration Mapping

All endpoints are served under `VITE_API_BASE_URL` (default: `http://localhost:8000/api/v1`).

| Frontend Feature | Backend Endpoint | HTTP Method | Request Schema | Response Schema |
|---|---|---|---|---|
| API Health & DB Readiness (`AppContext`, `DashboardPage`, `SettingsPage`) | `/api/v1/health`, `/api/v1/health/db` | `GET` | — | `HealthResponse`, `DatabaseHealthResponse` |
| Start New Autonomous Research (`NewResearchPage`) | `/api/v1/agent/research` | `POST` | `StartAgentResearchRequest` (`research_query`, `research_depth`, `title?`) | `StartAgentResearchResponse` (`session_id`, `status`, `research_depth`, `message`) |
| Live Session Status & Progress Polling (`ResearchDetailsPage`, `useResearchPolling`) | `/api/v1/agent/research/{session_id}` | `GET` | Path `session_id: UUID` | `AgentResearchStatusResponse` |
| Agent Decomposed Subtasks (`ResearchDetailsPage -> Agent Activity`) | `/api/v1/research/{session_id}/tasks` | `GET` | Path `session_id: UUID` | `SessionTasksResponse` |
| Synthesized Findings (`ResearchDetailsPage -> Findings`) | `/api/v1/research/{session_id}/findings` | `GET` | Path `session_id: UUID` | `SessionFindingsResponse` |
| Agent Execution Audit Logs (`ResearchDetailsPage -> Logs`) | `/api/v1/research/{session_id}/executions` | `GET` | Path `session_id: UUID` | `SessionExecutionsResponse` |
| Collected Sources & Credibility (`ResearchDetailsPage -> Sources`, `ReviewDetailsPage`) | `/api/v1/research/{session_id}/sources` | `GET` | Path `session_id: UUID` | `SessionSourcesResponse` |
| Claim Verification & Quality Metrics (`ResearchDetailsPage -> Verified Claims`, `ReviewDetailsPage`) | `/api/v1/research/{session_id}/verification` | `GET` | Path `session_id: UUID` | `VerificationSummaryResponse` |
| Formatted Traceable Citations (`ResearchDetailsPage -> Overview`) | `/api/v1/research/{session_id}/citations` | `GET` | Path `session_id: UUID` | `SessionCitationsResponse` |
| Dashboard KPIs & Research History Search/Filter/Pagination (`DashboardPage`, `ResearchHistoryPage`) | `/api/v1/research/sessions` | `GET` | Query `status?`, `search?`, `sort?`, `page`, `page_size` | `PaginatedSessionsResponse` |
| Generate PDF Report (`ResearchDetailsPage`) | `/api/v1/reports/{session_id}/generate` | `POST` | Path `session_id: UUID` | `ReportMetadataResponse` |
| Session Report Versions (`ResearchDetailsPage`, `ReportsPage`) | `/api/v1/reports/{session_id}/history` | `GET` | Path `session_id: UUID` | `ReportHistoryResponse` |
| Reports Catalog Archive (`ReportsPage`) | `/api/v1/reports` | `GET` | Query `status?`, `search?`, `page`, `page_size` | `ReportListResponse` |
| Single Report Metadata (`ReportsPage`) | `/api/v1/reports/{report_id}` | `GET` | Path `report_id: UUID` | `ReportMetadataResponse` |
| Binary PDF Stream Download & Preview (`ReportsPage`, `PdfPreviewModal`, `ResearchDetailsPage`) | `/api/v1/reports/{report_id}/download` | `GET` | Path `report_id: UUID`, Query `session_id?` | `application/pdf` (`FileResponse` with `Content-Disposition`) |
| Pending Human Review Queue (`PendingReviewsPage`, `DashboardLayout`) | `/api/v1/reviews/pending` | `GET` | — | `PendingReviewsResponse` |
| Review Detail Context & Audit History (`ReviewDetailsPage`) | `/api/v1/reviews/{session_id}` | `GET` | Path `session_id: UUID` | `ReviewDetailResponse` |
| Review Audit Log Only | `/api/v1/reviews/{session_id}/history` | `GET` | Path `session_id: UUID` | `ReviewHistoryResponse` |
| Approve Draft Report (`ReviewDetailsPage`) | `/api/v1/reviews/{session_id}/approve` | `POST` | `ApproveReviewRequest` (`comments?`) | `ReviewActionResponse` |
| Request Revision (`ReviewDetailsPage`) | `/api/v1/reviews/{session_id}/revise` | `POST` | `ReviseReviewRequest` (`comments`, `trigger_rerun`) | `ReviewActionResponse` |
| Reject Draft Report (`ReviewDetailsPage`) | `/api/v1/reviews/{session_id}/reject` | `POST` | `RejectReviewRequest` (`reason`) | `ReviewActionResponse` |
| Analytics KPIs & Charts (`AnalyticsPage`) | `/api/v1/analytics/summary` | `GET` | — | `AnalyticsSummaryResponse` |
