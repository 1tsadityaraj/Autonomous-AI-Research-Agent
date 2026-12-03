export const RESEARCH_DEPTH_OPTIONS = [
  {
    value: "quick",
    label: "Quick",
    description: "Fast 2-3 task overview with core sources (~1-2 min).",
    recommendedIterations: 1,
  },
  {
    value: "standard",
    label: "Standard",
    description: "Balanced multi-agent synthesis and verification (~3-5 min).",
    recommendedIterations: 2,
  },
  {
    value: "comprehensive",
    label: "Comprehensive",
    description: "Multi-angle decomposition, cross-verification, and structured draft.",
    recommendedIterations: 3,
  },
  {
    value: "deep",
    label: "Deep",
    description: "Exhaustive iterative research across primary literature and counter-claims.",
    recommendedIterations: 3,
  },
];

export const WORKFLOW_STAGES = [
  { key: "planning", label: "Planning", description: "Decomposing objective into sub-tasks" },
  { key: "researching", label: "Searching", description: "Collecting primary web & literature sources" },
  { key: "analyzing", label: "Analyzing", description: "Synthesizing evidence into structured findings" },
  { key: "verifying", label: "Verifying", description: "Cross-checking claims & detecting conflicts" },
  { key: "reporting", label: "Drafting", description: "Generating citation-backed report" },
  { key: "awaiting_approval", label: "Human Review", description: "Awaiting human reviewer decision" },
  { key: "completed", label: "Final Report", description: "Approved report & PDF ready" },
];

export const AGENT_STAGE_INDEX_MAP = {
  pending: 0,
  planner: 0,
  planning: 0,
  web_researcher: 1,
  researcher: 1,
  researching: 1,
  analyst: 2,
  analyzing: 2,
  verifier: 3,
  verifying: 3,
  supervisor: 3,
  report_writer: 4,
  reporting: 4,
  awaiting_approval: 5,
  completed: 6,
};

export const SESSION_STATUS_META = {
  pending: {
    label: "Pending",
    tone: "neutral",
    description: "Session queued and waiting to start.",
  },
  planning: {
    label: "Planning",
    tone: "info",
    description: "Planner agent is decomposing the research query.",
  },
  researching: {
    label: "Researching",
    tone: "info",
    description: "Search agents are collecting and extracting sources.",
  },
  analyzing: {
    label: "Analyzing",
    tone: "indigo",
    description: "Analysis agent is synthesizing findings.",
  },
  verifying: {
    label: "Verifying",
    tone: "amber",
    description: "Verification engine is checking claims against evidence.",
  },
  awaiting_approval: {
    label: "Awaiting Review",
    tone: "warning",
    description: "Draft ready for human review before finalization.",
  },
  completed: {
    label: "Completed",
    tone: "success",
    description: "Research finalized and report approved.",
  },
  failed: {
    label: "Failed",
    tone: "danger",
    description: "Workflow terminated due to an execution error.",
  },
  cancelled: {
    label: "Cancelled",
    tone: "neutral",
    description: "Session was cancelled or rejected during review.",
  },
  draft: {
    label: "Draft",
    tone: "info",
    description: "Draft PDF report generated.",
  },
  approved: {
    label: "Approved",
    tone: "success",
    description: "Approved by human reviewer.",
  },
  revision_requested: {
    label: "Revision Requested",
    tone: "warning",
    description: "Returned for multi-agent revision.",
  },
  rejected: {
    label: "Rejected",
    tone: "danger",
    description: "Rejected during human review.",
  },
};

export const VERIFICATION_STATUS_META = {
  supported: { label: "Supported", tone: "success" },
  partially_supported: { label: "Partially Supported", tone: "warning" },
  contradicted: { label: "Contradicted", tone: "danger" },
  insufficient_evidence: { label: "Insufficient Evidence", tone: "neutral" },
  unverified: { label: "Unverified", tone: "neutral" },
};

export const CREDIBILITY_STATUS_META = {
  high_evidence: { label: "High Evidence", tone: "success" },
  medium_evidence: { label: "Medium Evidence", tone: "info" },
  low_evidence: { label: "Low Evidence", tone: "warning" },
  duplicate_or_syndicated: { label: "Duplicate / Syndicated", tone: "danger" },
  inaccessible: { label: "Inaccessible", tone: "danger" },
  unassessed: { label: "Unassessed", tone: "neutral" },
  high: { label: "High Credibility", tone: "success" },
  medium: { label: "Medium Credibility", tone: "info" },
  low: { label: "Low Credibility", tone: "warning" },
  untrusted: { label: "Untrusted", tone: "danger" },
  unverified: { label: "Unverified", tone: "neutral" },
};

export const EXAMPLE_RESEARCH_PROMPTS = [
  {
    title: "Frontier LLM Architectures & Reasoning Bottlenecks",
    depth: "deep",
    query:
      "Research the latest developments in Large Language Models, compare dense vs. Mixture-of-Experts and test-time compute architectures, identify hallucination and context bottlenecks, and analyze future research opportunities.",
  },
  {
    title: "Solid-State EV Batteries Commercialization Outlook",
    depth: "comprehensive",
    query:
      "Analyze the current commercialization timeline of solid-state batteries for electric vehicles, compare sulfide, oxide, and polymer electrolytes, evaluate manufacturing cost barriers, and verify OEM 2026-2030 pilot claims.",
  },
  {
    title: "Enterprise AI Agent Frameworks Security & Governance",
    depth: "standard",
    query:
      "Compare production multi-agent orchestration frameworks for enterprise workflows, evaluate prompt injection and tool-use security risks, and identify emerging governance and observability standards.",
  },
];

export const ACTIVE_SESSION_STATUSES = new Set([
  "pending",
  "planning",
  "researching",
  "analyzing",
  "verifying",
]);

export const TERMINAL_OR_PAUSED_STATUSES = new Set([
  "awaiting_approval",
  "completed",
  "failed",
  "cancelled",
]);
