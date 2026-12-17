import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { useTranslation } from "react-i18next";
import { supabase } from "./lib/supabase";

type RequirementStatus = "Confirmed" | "Unclear" | "Missing";

type RiskImpact = "High" | "Medium" | "Low";


type ProjectRisk = {
  requirement: string;
  category: string;
  impact: RiskImpact;
  status: RequirementStatus;
  reason: string;
  potential_impact: string;
  recommended_action: string;
};
type RiskMitigationStatus = "Open" | "In Progress" | "Resolved";

type RiskMitigation = {
  id?: string;
  project_id: string;
  risk_requirement: string;
  risk_category: string;
  status: RiskMitigationStatus;
  assigned_to: string;
  mitigation_notes: string;
  created_at?: string;
  updated_at?: string;
};
type RiskAnalysis = {
  readiness: "Ready to Start" | "Needs Clarification" | "Not Ready";
  total_risks: number;
  risks: ProjectRisk[];
  prediction_source?: "Gemini AI" | "Rule-based fallback";
};

type Requirement = {
  requirement: string;
  status: RequirementStatus;
  evidence: string | null;
};

type AnalysisResponse = {
  original_request: string;
  requirements: Requirement[];
  clarification_questions: string[];
  analysis_source?: "gemini" | "rule_based_fallback";
  risk_analysis: RiskAnalysis;
};

type ProjectBrief = {
  overview: string;
  confirmedRequirements: string;
  scopeNotes: string;
  unresolvedInformation: string;
};

type ChecklistItem = {
  id: number;
  text: string;
  completed: boolean;
};
type SavedProject = {
  id: string;
  name: string;
  original_request: string;
  analysis: AnalysisResponse & {
    _brief?: ProjectBrief;
    _checklist?: ChecklistItem[];
  };
  created_at: string;
};
type ProjectReview = {
  id: string;
  project_id: string;
  reviewer_name: string;
  comment: string;
  status: "Pending" | "Approved" | "Changes Requested";
  category?: "Bug" | "Requirement" | "Design" | "Suggestion";
  rating?: number;
  priority?: "Low" | "Medium" | "High";
  created_at: string;
  updated_at: string;
};
type SavedProjectSummary = {
  id: string;
  name: string;
  created_at: string;
  updated_at: string;
};
type QuestionPriority = "Blocks Quote" | "Blocks Start" | "Nice to Know";

type PrioritizedQuestion = {
  question: string;
  priority: QuestionPriority;
};

const quoteImpactSignals = ["budget", "pricing", "cost", "price", "scope", "feature", "functionality", "platform", "integration", "payment", "variant"];
const startImpactSignals = ["deadline", "timeline", "delivery", "launch", "start", "approval", "access", "content", "asset", "credential", "dependency", "tracking"];

function questionTokens(value: string): string[] {
  return value.toLowerCase().match(/[a-z0-9]+/g) ?? [];
}

function hasImpactSignal(tokens: string[], signal: string): boolean {
  return tokens.some((token) => token === signal || token === `${signal}s`);
}

function questionPriority(question: string, requirements: Requirement[]): QuestionPriority {
  const questionWordSet = new Set(questionTokens(question));
  const relatedUnresolvedContext = requirements
    .filter((item) => item.status !== "Confirmed")
    .filter((item) => {
      const requirementWords = questionTokens(item.requirement).filter((word) => word.length > 3);
      return requirementWords.some((word) => questionWordSet.has(word) || questionWordSet.has(`${word}s`));
    })
    .map((item) => item.requirement)
    .join(" ");
  const searchableTokens = questionTokens(`${question} ${relatedUnresolvedContext}`);

  if (quoteImpactSignals.some((signal) => hasImpactSignal(searchableTokens, signal))) {
    return "Blocks Quote";
  }

  if (startImpactSignals.some((signal) => hasImpactSignal(searchableTokens, signal))) {
    return "Blocks Start";
  }

  return "Nice to Know";
}

function prioritizeQuestions(analysis: AnalysisResponse): PrioritizedQuestion[] {
  return analysis.clarification_questions.map((question) => ({
    question,
    priority: questionPriority(question, analysis.requirements),
  }));
}


function buildProjectBrief(requirements: Requirement[]): ProjectBrief {
  const confirmed = requirements.filter(
    (item) => item.status === "Confirmed"
  );

  const unresolved = requirements.filter(
    (item) => item.status !== "Confirmed"
  );

  const projectType = confirmed.find(
    (item) =>
      ["Website or online store", "Logo design"].includes(item.requirement)
  );

  const context = confirmed.find(
    (item) => item.requirement.startsWith("Context:")
  );

  const deadline = confirmed.find(
    (item) => item.requirement === "Deadline"
  );

  const capabilities = confirmed
    .filter(
      (item) =>
        item.requirement.startsWith("Feature:") ||
        [
          "Browse products",
          "Add items to cart",
          "Checkout",
          "Product details",
        ].includes(item.requirement)
    )
    .map((item) => item.evidence?.trim())
    .filter((evidence): evidence is string => Boolean(evidence))
    .map((evidence) =>
      evidence
        .replace(/\s+and\s+launched? within\b.*$/i, "")
        .replace(/^include\s+/i, "")
        .replace(/^be responsive$/i, "responsive design")
        .trim()
    )
    .filter(Boolean)
    .filter(
      (evidence, index, items) =>
        items.findIndex(
          (item) => item.toLowerCase() === evidence.toLowerCase()
        ) === index
    );

  const overviewParts: string[] = [];

  if (projectType?.evidence) {
    overviewParts.push(
      `The confirmed project type is ${projectType.evidence}.`
    );
  } else {
    overviewParts.push(
      "The project covers the confirmed requirements listed below."
    );
  }

  if (context?.evidence) {
    overviewParts.push(
      `The project context is ${context.evidence.replace(/^for\s+/i, "")}.`
    );
  }

  if (capabilities.length > 0) {
    overviewParts.push(
      `Confirmed capabilities include ${capabilities.join(", ")}.`
    );
  }

  if (deadline?.evidence) {
    overviewParts.push(
      `The requested timeline is ${deadline.evidence}.`
    );
  }

  return {
    overview: overviewParts.join(" "),

    confirmedRequirements: confirmed.length
      ? confirmed
          .map(
            (item) =>
              `- ${item.requirement}${item.evidence ? `: ${item.evidence}` : ""}`
          )
          .join("\n")
      : "No confirmed requirements yet.",

    scopeNotes:
      "Only the confirmed requirements are included as committed scope. Additional scope is To be confirmed.",

    unresolvedInformation: unresolved.length
      ? unresolved
          .map((item) => `${item.requirement}: To be confirmed`)
          .join("\n")
      : "No unresolved requirements.",
  };
}

function buildChecklist(requirements: Requirement[]): ChecklistItem[] {
  const confirmed = requirements.filter(
    (item) => item.status === "Confirmed"
  );

  const checklist: ChecklistItem[] = [];

  const context = confirmed.find((item) =>
    item.requirement.toLowerCase().startsWith("context:")
  );

  const projectContext = context?.evidence
    ?.replace(/^for\s+/i, "")
    .trim();

  confirmed.forEach((item) => {
    const name = item.requirement.toLowerCase();
    const evidence = item.evidence?.trim() ?? "";

    let text = "";

    if (name === "target audience") {
      text = `Define the primary audience as ${evidence}.`;
    } else if (name === "deadline") {
      text = `Plan and track project delivery against the deadline: ${evidence}.`;
    } else if (name === "website or online store") {
      text = projectContext
        ? `Develop the ${evidence} for ${projectContext}.`
        : `Develop the ${evidence}.`;
    } else if (name === "business type") {
      text = `Align the website structure and content with the context: ${evidence}.`;
    } else if (name === "website type/pages") {
      text = `Create the required pages: ${evidence}.`;
    } else if (
      name === "core features" ||
      name === "core functionality"
    ) {
      text = `Implement the confirmed features: ${evidence}.`;
    } else if (name === "responsive behavior") {
      text = `Ensure responsive behavior: ${evidence}.`;
    } else if (name.startsWith("context:")) {
      return;
    } 
 else if (name.startsWith("feature:") && evidence) {
  const cleanEvidence = evidence
    .replace(/\s+and\s+launch(?:ed)? within\b.*$/i, "")
    .trim();

  if (!cleanEvidence) return;

  // Avoid duplicating the Browse products checklist item.
  if (
    cleanEvidence.toLowerCase() === "include product listings" &&
    confirmed.some(
      (entry) =>
        entry.requirement.toLowerCase() === "browse products"
    )
  ) {
    return;
  }

  const displayEvidence = cleanEvidence.replace(
    /^be responsive$/i,
    "responsive design"
  );

  text = `Implement the confirmed feature: ${displayEvidence}.`;

    } else {
      const cleanEvidence = evidence
        .replace(/\s+and\s+launch(?:ed)? within\b.*$/i, "")
        .trim();

      text = `Address the confirmed requirement: ${item.requirement}${
        cleanEvidence ? ` (${cleanEvidence})` : ""
      }.`;
    }

    checklist.push({
      id: checklist.length,
      text,
      completed: false,
    });
  });

  return checklist;
}



// Vite proxies this path to http://127.0.0.1:8000/analyze during development.
const API_BASE_URL = import.meta.env.DEV
  ? "/api"
  : "https://briefready-api-backend.vercel.app";

const API_ENDPOINT = `${API_BASE_URL}/analyze`;

function SparkleIcon() {
  return (
    <svg aria-hidden="true" viewBox="0 0 24 24" className="sparkle-icon">
      <path d="m12 2 1.45 6.55L20 10l-6.55 1.45L12 18l-1.45-6.55L4 10l6.55-1.45L12 2Z" />
      <path d="m19 15 .65 2.35L22 18l-2.35.65L19 21l-.65-2.35L16 18l2.35-.65L19 15Z" />
    </svg>
  );
}

function ArrowIcon() {
  return (
    <svg aria-hidden="true" viewBox="0 0 24 24" className="arrow-icon">
      <path d="M5 12h13M13 6l6 6-6 6" />
    </svg>
  );
}

function CheckIcon() {
  return (
    <svg aria-hidden="true" viewBox="0 0 24 24" className="check-icon">
      <path d="m5 12 4.5 4.5L19 7" />
    </svg>
  );
}

function RequirementCard({
  item,
  isSelected,
  onSelect,
}: {
  item: Requirement;
  isSelected: boolean;
  onSelect: () => void;
}) {
  const statusClass = item.status.toLowerCase();
  const isSelectable = item.status !== "Missing";

  function handleKeyDown(event: KeyboardEvent<HTMLElement>) {
    if (!isSelectable || (event.key !== "Enter" && event.key !== " ")) {
      return;
    }

    event.preventDefault();
    onSelect();
  }

  return (
    <article
      className={`requirement-card ${statusClass}${isSelected ? " selected" : ""}${isSelectable ? " is-clickable" : ""}`}
      {...(isSelectable
        ? {
            role: "button",
            tabIndex: 0,
            "aria-pressed": isSelected,
            onClick: onSelect,
            onKeyDown: handleKeyDown,
          }
        : {})}
    >
      <span className={`status-pill ${statusClass}`}>
        {item.status === "Confirmed" && <CheckIcon />}
        {item.status}
      </span>
      <h3>{item.requirement}</h3>
      <div className="evidence-line">
        <span>Evidence</span>
        <p>{item.evidence ? `“${item.evidence}”` : "No evidence provided"}</p>
      </div>
    </article>
  );
}

function RequestEvidencePanel({
  request,
  selectedRequirement,
  onClear,
}: {
  request: string;
  selectedRequirement: Requirement | null;
  onClear: () => void;
}) {
  const evidence = selectedRequirement?.evidence;
  const evidenceStart = evidence ? request.indexOf(evidence) : -1;
  const hasMatch = evidenceStart >= 0 && evidence !== undefined;

  return (
    <div className="request-evidence-panel" aria-live="polite">
      <div className="request-evidence-header">
        <div>
          <span>Original project request</span>
          {selectedRequirement && (
            <p>Evidence for: {selectedRequirement.requirement}</p>
          )}
        </div>
        {selectedRequirement && (
          <button className="clear-highlight" type="button" onClick={onClear}>
            Clear highlight
          </button>
        )}
      </div>

      {!selectedRequirement ? (
        <p className="request-text">{request}</p>
      ) : !evidence ? (
        <p className="highlight-message">
          No evidence was returned for this requirement, so nothing can be highlighted.
        </p>
      ) : !hasMatch ? (
        <p className="highlight-message">
          The returned evidence could not be found in the original request, so nothing was highlighted.
        </p>
      ) : (
        <p className="request-text">
          {request.slice(0, evidenceStart)}
          <mark>{evidence}</mark>
          {request.slice(evidenceStart + evidence.length)}
        </p>
      )}
    </div>
  );
}


function ProjectBriefPanel({
  brief,
  onChange,
  onCopy,
}: {
  brief: ProjectBrief;
  onChange: (field: keyof ProjectBrief, value: string) => void;
  onCopy: () => void;
}) {
  return (
    <section
      className="editable-panel brief-panel brief-editor-panel"
      aria-labelledby="brief-heading"
    >
      <div className="brief-editor-header">
        <div>
          <p className="section-kicker">03 / PROJECT BRIEF</p>
          <h2 id="brief-heading">A working brief you can refine.</h2>
          <p className="brief-editor-intro">
            A structured view of what is known, agreed, and still to be decided.
          </p>
        </div>

        <button className="secondary-button" type="button" onClick={onCopy}>
          Copy brief
        </button>
      </div>

      <div className="brief-document">
        <label className="brief-document-section brief-overview">
          <span className="brief-section-heading">
            <span className="brief-section-number">01</span>
            <span>
              <strong>Project overview</strong>
              <small>The project at a glance</small>
            </span>
          </span>
          <textarea
            value={brief.overview}
            onChange={(event) => onChange("overview", event.target.value)}
            rows={4}
            aria-label="Project overview"
          />
        </label>

        <div className="brief-document-divider" />

        <label className="brief-document-section">
          <span className="brief-section-heading">
            <span className="brief-section-number">02</span>
            <span>
              <strong>Confirmed requirements</strong>
              <small>What has been explicitly agreed</small>
            </span>
          </span>
          <textarea
            value={brief.confirmedRequirements}
            onChange={(event) =>
              onChange("confirmedRequirements", event.target.value)
            }
            rows={6}
            aria-label="Confirmed requirements"
          />
        </label>

        <div className="brief-document-divider" />

        <label className="brief-document-section">
          <span className="brief-section-heading">
            <span className="brief-section-number">03</span>
            <span>
              <strong>Scope notes</strong>
              <small>Boundaries and scope considerations</small>
            </span>
          </span>
          <textarea
            value={brief.scopeNotes}
            onChange={(event) => onChange("scopeNotes", event.target.value)}
            rows={3}
            aria-label="Scope notes"
          />
        </label>

        <div className="brief-document-divider" />

        <label className="brief-document-section brief-unresolved">
          <span className="brief-section-heading">
            <span className="brief-section-number">04</span>
            <span>
              <strong>Unresolved information</strong>
              <small>Decisions that still need clarification</small>
            </span>
          </span>
          <textarea
            value={brief.unresolvedInformation}
            onChange={(event) =>
              onChange("unresolvedInformation", event.target.value)
            }
            rows={5}
            aria-label="Unresolved information"
          />
        </label>
      </div>

      <div className="brief-editor-footer">
        <span>Editable project brief</span>
        <span>Review and refine before sharing</span>
      </div>
    </section>
  );
}


function ChecklistPanel({
  
  items,
  onAdd,
  onChange,
  onToggle,
  onDelete,
  onCopy,
}: {
  items: ChecklistItem[];
  onAdd: () => void;
  onChange: (id: number, text: string) => void;
  onToggle: (id: number) => void;
  onDelete: (id: number) => void;
  onCopy: () => void;
}) {
  const { t } = useTranslation();
  return (
    <section className="editable-panel checklist-panel" aria-labelledby="checklist-heading">
      <div className="editable-panel-header">
        <div>
          <p className="section-kicker">04 / Deliverables checklist</p>
          <h2 id="checklist-heading">Keep confirmed work visible.</h2>
        </div>
        <button className="secondary-button" type="button" onClick={onCopy}>Copy checklist</button>
      </div>
      <p className="panel-description">Started from explicitly confirmed requirements. Add only what you want to track.</p>
      <div className="checklist-items">
        {items.length === 0 && (
          <p className="empty-checklist">No confirmed requirements yet. Add an item when you are ready.</p>
        )}
        {items.map((item) => (
          <div className={`checklist-item${item.completed ? " completed" : ""}`} key={item.id}>
            <input
              className="checklist-check"
              type="checkbox"
              checked={item.completed}
              onChange={() => onToggle(item.id)}
              aria-label={`Mark ${item.text || "checklist item"} as completed`}
            />
            <input
              className="checklist-input"
              type="text"
              value={item.text}
              onChange={(event) => onChange(item.id, event.target.value)}
              placeholder={t("checklistItemPlaceholder")}
              aria-label="Checklist item"
            />
            <button className="delete-item" type="button" onClick={() => onDelete(item.id)} aria-label="Delete checklist item">
              ×
            </button>
          </div>
        ))}
      </div>
      <button className="add-item-button" type="button" onClick={onAdd}>+ Add item</button>
    </section>
  );
}

function getDisplayRequirements(requirements: Requirement[]): Requirement[] {
  const names = new Set(
    requirements.map((item) => item.requirement.toLowerCase())
  );

  return requirements.filter((item) => {
    const name = item.requirement.toLowerCase();

    // Individual feature facts are already represented by Core features.
    if (name.startsWith("feature:") && names.has("core features")) {
      return false;
    }

    // Individual page facts are represented by Website type/pages.
    if (name.startsWith("page:") && names.has("website type/pages")) {
      return false;
    }

    // Duplicate website page-list fact.
    if (
      name.startsWith("website type/pages:") &&
      names.has("website type/pages")
    ) {
      return false;
    }

    // Individual content facts are represented by Content.
    if (name.startsWith("content:") && names.has("content")) {
      return false;
    }

    // Responsive evidence is already represented by Responsive behavior.
    if (
  name.startsWith("deliverable:") &&
  /mobile[- ]responsive|responsive/i.test(item.evidence ?? "") &&
  requirements.some(
    (requirement) =>
      requirement.requirement.toLowerCase() === "responsive behavior" &&
      requirement.status === "Confirmed"
  )
) {
  return false;
}

    return true;
  });
}
type WorkspaceSection =
  | "overview"
  | "projects"
  | "scope-changes"
  | "requirements"
  | "team-reviews";
function App() {
  const { t, i18n } = useTranslation();
    const [session, setSession] = useState<import("@supabase/supabase-js").Session | null>(null);
  const [authLoading, setAuthLoading] = useState(true);
  const [authMode, setAuthMode] = useState<"login" | "signup">("login");
const [authEmail, setAuthEmail] = useState("demo@briefready.app");
const [authPassword, setAuthPassword] = useState("BriefReady@Demo123");
  const [authError, setAuthError] = useState("");
  const [authMessage, setAuthMessage] = useState("");
  const [isAuthenticating, setIsAuthenticating] = useState(false);
    useEffect(() => {
    let mounted = true;

    supabase.auth.getSession().then(({ data: { session } }) => {
      if (mounted) {
        setSession(session);
        setAuthLoading(false);
      }
    });

    const {
      data: { subscription },
    } = supabase.auth.onAuthStateChange((_event, session) => {
      setSession(session);
      setAuthLoading(false);
    });

    return () => {
      mounted = false;
      subscription.unsubscribe();
    };
  }, []);
  const [request, setRequest] = useState("");
  const [analysis, setAnalysis] = useState<AnalysisResponse | null>(null);
  const [riskMitigations, setRiskMitigations] = useState<RiskMitigation[]>([]);
const [riskMitigationLoading, setRiskMitigationLoading] = useState(false);
const [savingRiskKey, setSavingRiskKey] = useState<string | null>(null);
const [riskMitigationError, setRiskMitigationError] = useState("");
  const [selectedRequirementIndex, setSelectedRequirementIndex] = useState<number | null>(null);
  const [brief, setBrief] = useState<ProjectBrief | null>(null);
  const [checklist, setChecklist] = useState<ChecklistItem[]>([]);
  const [nextChecklistId, setNextChecklistId] = useState(0);
  const [copyStatus, setCopyStatus] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [loadedProjectId, setLoadedProjectId] = useState<string | null>(null);
const [projectName, setProjectName] = useState("");
const [savedProjects, setSavedProjects] = useState<SavedProjectSummary[]>([]);
const [scopeProjectId, setScopeProjectId] = useState("");
const [updatedClientRequest, setUpdatedClientRequest] = useState("");
const [isComparingScope, setIsComparingScope] = useState(false);
const [scopeComparison, setScopeComparison] = useState<{
  added: string[];
  modified: {
    original: string;
    updated: string;
  }[];
  removed: string[];
} | null>(null);
const [scopeError, setScopeError] = useState("");
const [scopeManualReview, setScopeManualReview] = useState("");
const [projectSearch, setProjectSearch] = useState("");
const filteredProjects = savedProjects.filter((project) =>
  project.name.toLowerCase().includes(projectSearch.trim().toLowerCase())
);
const [isSavingProject, setIsSavingProject] = useState(false);
const [deletingProjectId, setDeletingProjectId] = useState<string | null>(null);
const [hasUnsavedChanges, setHasUnsavedChanges] = useState(false);
const [currentPage, setCurrentPage] = useState<"dashboard" | "workspace">("dashboard");
const [workspaceSection, setWorkspaceSection] =
  useState<WorkspaceSection>("overview");
  const [workspaceProject, setWorkspaceProject] =
  useState<SavedProject | null>(null);
const [reviews, setReviews] = useState<ProjectReview[]>([]);
const [isLoadingReviews, setIsLoadingReviews] = useState(false);
const [isSubmittingReview, setIsSubmittingReview] = useState(false);

const [reviewerName, setReviewerName] = useState("");
const [reviewComment, setReviewComment] = useState("");
const [reviewCategory, setReviewCategory] = useState<
  "Bug" | "Requirement" | "Design" | "Suggestion"
>("Suggestion");

const [reviewRating, setReviewRating] = useState(5);

const [reviewPriority, setReviewPriority] = useState<
  "Low" | "Medium" | "High"
>("Medium");
const [editingReviewId, setEditingReviewId] = useState<string | null>(null);
const [isLoadingWorkspaceProject, setIsLoadingWorkspaceProject] =
  useState(false);

const [isSavingWorkspaceProject, setIsSavingWorkspaceProject] =
  useState(false);
  const analysisRequestId = useRef(0);
  const resultsRef = useRef<HTMLElement | null>(null);
 useEffect(() => {
  if (session) {
    void loadSavedProjects();
  } else {
    setSavedProjects([]);
  }
}, [session]);
const authenticatedFetch = async (
  input: RequestInfo | URL,
  init: RequestInit = {}
) => {
  const {
    data: { session: currentSession },
  } = await supabase.auth.getSession();

  if (!currentSession) {
    throw new Error("Please log in to continue.");
  }

  const headers = new Headers(init.headers);
  headers.set("Authorization", `Bearer ${currentSession.access_token}`);

  return fetch(input, { ...init, headers });
};


const handleAuth = async (event: FormEvent<HTMLFormElement>) => {
  event.preventDefault();
  setAuthError("");
  setAuthMessage("");
  setIsAuthenticating(true);

  try {
    if (authMode === "signup") {
      const { data, error } = await supabase.auth.signUp({
        email: authEmail.trim(),
        password: authPassword,
      });

      if (error) throw error;

      if (data.session) {
        setSession(data.session);
      } else {
        setAuthMessage(
          "Account created! Please confirm your email, then log in."
        );
      }
    } else {
      const { data, error } = await supabase.auth.signInWithPassword({
        email: authEmail.trim(),
        password: authPassword,
      });

      if (error) throw error;

      setSession(data.session);
    }
  } catch (error) {
    setAuthError(
      error instanceof Error ? error.message : "Authentication failed."
    );
  } finally {
    setIsAuthenticating(false);
  }
};


  const handleLogout = async () => {
    const { error } = await supabase.auth.signOut();

    if (error) {
      setAuthError(error.message);
      return;
    }

    setSession(null);
  };
useEffect(() => {
  if (!loadedProjectId) {
    setRiskMitigations([]);
    return;
  }

  let cancelled = false;

  async function fetchRiskMitigations() {
    setRiskMitigationLoading(true);
    setRiskMitigationError("");

    try {
      const response = await fetch(
        `${API_BASE_URL}/projects/${loadedProjectId}/risk-mitigations`
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          data.detail || "Unable to load risk mitigations."
        );
      }

      if (!cancelled) {
        setRiskMitigations(data.mitigations ?? []);
      }
    } catch (error) {
      if (!cancelled) {
        setRiskMitigationError(
          error instanceof Error
            ? error.message
            : "Unable to load risk mitigations."
        );
      }
    } finally {
      if (!cancelled) {
        setRiskMitigationLoading(false);
      }
    }
  }

  void fetchRiskMitigations();

  return () => {
    cancelled = true;
  };
}, [loadedProjectId]);
 useEffect(() => {
  if (loadedProjectId && analysis) {
    resultsRef.current?.scrollIntoView({
      behavior: "smooth",
      block: "start",
    });
  }
}, [loadedProjectId, analysis]);
  const prioritizedQuestions = analysis ? prioritizeQuestions(analysis) : [];
  const displayRequirements = analysis
  ? getDisplayRequirements(analysis.requirements)
  : [];

  const confirmedCount = displayRequirements.filter(
    (item) => item.status === "Confirmed"
  ).length;

  const totalRequirementCount = displayRequirements.length;

  const completionScore = totalRequirementCount > 0
    ? Math.round((confirmedCount / totalRequirementCount) * 100)
    : 0;
 


function handleExportPDF() {
  const element = resultsRef.current;

  if (!element) {
    setError("Unable to generate the project report.");
    return;
  }

  setError("");

  const printWindow = window.open("", "_blank");

  if (!printWindow) {
    setError("Please allow pop-ups to export the PDF.");
    return;
  }

  const styles = Array.from(
    document.querySelectorAll('link[rel="stylesheet"], style')
  )
    .map((item) => item.outerHTML)
    .join("\n");

  printWindow.document.open();

  printWindow.document.write(`
    <!DOCTYPE html>
    <html>
      <head>
        <meta charset="UTF-8" />
        <meta name="viewport" content="width=device-width, initial-scale=1.0" />
        <title>BriefReady Project Report</title>
        ${styles}

        <style>
          @page {
            size: A4;
            margin: 14mm;
          }

          body {
            background: #ffffff !important;
            color: #222222 !important;
            margin: 0 !important;
            padding: 0 !important;
            font-family: Arial, sans-serif;
            -webkit-print-color-adjust: exact;
            print-color-adjust: exact;
          }

          .results-section {
            width: 100% !important;
            max-width: none !important;
            margin: 0 !important;
            padding: 0 !important;
            overflow: visible !important;
          }

          .results-section * {
            max-width: 100%;
            box-sizing: border-box;
          }

          .export-pdf-button,
          button,
          .checklist-check,
          .delete-item,
          .add-item-button,
          .clear-highlight {
            display: none !important;
          }

          .brief-editor-panel,
          .brief-document,
          .risk-panel {
            overflow: visible !important;
            height: auto !important;
            max-height: none !important;
          }

          textarea,
          input {
            resize: none !important;
            color: #222222 !important;
            background: #ffffff !important;
            border: none !important;
            box-shadow: none !important;
            overflow: visible !important;
            width: 100% !important;
          }

          .requirement-card,
          .risk-card,
          .brief-document-section,
          .checklist-item,
          .questions-panel li,
          .completion-score-card {
            break-inside: avoid;
            page-break-inside: avoid;
          }

          h1, h2, h3 {
            break-after: avoid;
            page-break-after: avoid;
          }

          * {
            overflow-wrap: anywhere;
          }
        </style>
      </head>

      <body>
        ${element.outerHTML}
      </body>
    </html>
  `);

  printWindow.document.close();

  printWindow.onload = () => {
    printWindow.focus();

    setTimeout(() => {
      printWindow.print();
    }, 500);
  };
}

function resetAnalysisState() {
  setAnalysis(null);
  setSelectedRequirementIndex(null);
  setBrief(null);
  setChecklist([]);
  setNextChecklistId(0);
  setCopyStatus(null);
  setLoadedProjectId(null);
  setProjectName("");
  setHasUnsavedChanges(false);
}
async function loadSavedProjects() {
  try {
    const response = await authenticatedFetch(`${API_BASE_URL}/projects`);

if (!response.ok) {
  const errorText = await response.text();
  console.error("Projects API failed:", response.status, errorText);
  throw new Error(`Unable to load saved projects: ${response.status}`);
}

    const data = await response.json();

    setSavedProjects(data.projects ?? []);
  } catch (error) {
    console.error("Load projects error:", error);
    setError("Could not load saved projects. Please try again.");
  }
}
async function saveProject() {
  if (!analysis || !brief) {
    setError("Please analyze a project before saving.");
    return;
  }

  const name = projectName.trim();

  if (!name) {
    setError("Please enter a project name.");
    return;
  }

  setIsSavingProject(true);
  setError(null);

  try {
    const projectData = {
      name,
      original_request: request,
      analysis: {
        ...analysis,
        _brief: brief,
        _checklist: checklist,
      },
    };

    const isUpdating = Boolean(loadedProjectId);

    const response = await authenticatedFetch(
      isUpdating
        ? `${API_BASE_URL}/projects/${loadedProjectId}`
        : `${API_BASE_URL}/projects`,
      {
        method: isUpdating ? "PUT" : "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(projectData),
      }
    );

    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.detail || "Unable to save project.");
    }

    setLoadedProjectId(data.project.id);
    setProjectName(data.project.name);
    setHasUnsavedChanges(false);

    await loadSavedProjects();

    setCopyStatus(
      isUpdating ? "Project updated successfully" : "Project saved successfully"
    );
  } catch (error) {
    setError(
      error instanceof Error ? error.message : "Failed to save project."
    );
  } finally {
    setIsSavingProject(false);
  }
}
async function openProject(projectId: string) {
  try {
    setError(null);

   const response = await authenticatedFetch(
  `${API_BASE_URL}/projects/${projectId}`
);
    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.detail || "Unable to open project.");
    }

    const project = data.project;
    const savedAnalysis = project.analysis as SavedProject["analysis"];

    const {
      _brief,
      _checklist,
      ...analysisData
    } = savedAnalysis;

    const filteredRequirements = getDisplayRequirements(
      analysisData.requirements
    );

    const restoredChecklist =
      _checklist ?? buildChecklist(filteredRequirements);
    setCurrentPage("dashboard");
    setRequest(project.original_request);
    setProjectName(project.name);
    setLoadedProjectId(project.id);
    setAnalysis(analysisData);
    setBrief(
      _brief ?? buildProjectBrief(filteredRequirements)
    );
    setChecklist(restoredChecklist);

    setNextChecklistId(
      restoredChecklist.length
        ? Math.max(...restoredChecklist.map((item) => item.id)) + 1
        : filteredRequirements.length
    );

    setSelectedRequirementIndex(null);
    setCopyStatus("Project opened successfully");
    setHasUnsavedChanges(false);
  } catch (error) {
    setError(
      error instanceof Error
        ? error.message
        : "Failed to open project."
    );
  }
}
async function loadWorkspaceProject(projectId: string) {
  if (!projectId) {
    setWorkspaceProject(null);
    return;
  }

  setIsLoadingWorkspaceProject(true);
  setError(null);

  try {
    const response = await authenticatedFetch(
  `${API_BASE_URL}/projects/${projectId}`
);

    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.detail || "Unable to load project.");
    }

    const project = data.project as SavedProject;

    const requirements = getDisplayRequirements(
      project.analysis.requirements
    );

    setWorkspaceProject({
      ...project,
      analysis: {
        ...project.analysis,
        _brief:
          project.analysis._brief ??
          buildProjectBrief(requirements),
        _checklist:
          project.analysis._checklist ??
          buildChecklist(requirements),
      },
    });
        await loadProjectReviews(projectId);
  } catch (error) {
    setWorkspaceProject(null);
    setError(
      error instanceof Error
        ? error.message
        : "Unable to load selected project."
    );
  } finally {
    setIsLoadingWorkspaceProject(false);
  }
}
function updateWorkspaceBrief(
  field: keyof ProjectBrief,
  value: string
) {
  setWorkspaceProject((current) => {
    if (!current) return null;

    return {
      ...current,
      analysis: {
        ...current.analysis,
        _brief: {
          ...(current.analysis._brief ?? {
            overview: "",
            confirmedRequirements: "",
            scopeNotes: "",
            unresolvedInformation: "",
          }),
          [field]: value,
        },
      },
    };
  });
}

function updateWorkspaceChecklist(itemId: number, text: string) {
  setWorkspaceProject((current) => {
    if (!current) return null;

    return {
      ...current,
      analysis: {
        ...current.analysis,
        _checklist: (current.analysis._checklist ?? []).map((item) =>
          item.id === itemId ? { ...item, text } : item
        ),
      },
    };
  });
}

function toggleWorkspaceChecklist(itemId: number) {
  setWorkspaceProject((current) => {
    if (!current) return null;

    return {
      ...current,
      analysis: {
        ...current.analysis,
        _checklist: (current.analysis._checklist ?? []).map((item) =>
          item.id === itemId
            ? { ...item, completed: !item.completed }
            : item
        ),
      },
    };
  });
}

function deleteWorkspaceChecklist(itemId: number) {
  setWorkspaceProject((current) => {
    if (!current) return null;

    return {
      ...current,
      analysis: {
        ...current.analysis,
        _checklist: (current.analysis._checklist ?? []).filter(
          (item) => item.id !== itemId
        ),
      },
    };
  });
}
function addWorkspaceChecklistItem() {
  setWorkspaceProject((current) => {
    if (!current) return null;

    const items = current.analysis._checklist ?? [];

    const nextId =
      items.length > 0
        ? Math.max(...items.map((item) => item.id)) + 1
        : 1;

    return {
      ...current,
      analysis: {
        ...current.analysis,
        _checklist: [
          ...items,
          {
            id: nextId,
            text: "New requirement",
            completed: false,
          },
        ],
      },
    };
  });
}
async function saveWorkspaceProject() {
  if (!workspaceProject) return;

  setIsSavingWorkspaceProject(true);
  setError(null);

  try {
   const response = await authenticatedFetch(
  `${API_BASE_URL}/projects/${workspaceProject.id}`,
      {
        method: "PUT",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          name: workspaceProject.name,
          original_request: workspaceProject.original_request,
          analysis: {
            ...workspaceProject.analysis,
            _brief: workspaceProject.analysis._brief,
            _checklist: workspaceProject.analysis._checklist,
          },
        }),
      }
    );

    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.detail || "Unable to save project.");
    }

    setWorkspaceProject(data.project as SavedProject);
    await loadSavedProjects();
    setCopyStatus("Requirements saved successfully!");
  } catch (error) {
    setError(
      error instanceof Error
        ? error.message
        : "Unable to save requirements."
    );
  } finally {
    setIsSavingWorkspaceProject(false);
  }
}

async function loadProjectReviews(projectId: string) {
  if (!projectId) {
    setReviews([]);
    return;
  }

  setIsLoadingReviews(true);
  setError(null);

  try {
    const response = await authenticatedFetch(
  `${API_BASE_URL}/projects/${projectId}/reviews`

    );

    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.detail || "Unable to load reviews.");
    }

    setReviews(data.reviews ?? []);
  } catch (error) {
    setReviews([]);
    setError(
      error instanceof Error
        ? error.message
        : "Unable to load project reviews."
    );
  } finally {
    setIsLoadingReviews(false);
  }
}
function updateRiskMitigationDraft(
  risk: ProjectRisk,
  field: "status" | "assigned_to" | "mitigation_notes",
  value: string
) {
  if (!loadedProjectId) return;

  setRiskMitigations((current) => {
    const existing = current.find(
      (item) =>
        item.risk_requirement === risk.requirement &&
        item.risk_category === risk.category
    );

    const updated: RiskMitigation = {
      project_id: loadedProjectId,
      risk_requirement: risk.requirement,
      risk_category: risk.category,
      status: existing?.status ?? "Open",
      assigned_to: existing?.assigned_to ?? "",
      mitigation_notes: existing?.mitigation_notes ?? "",
      ...existing,
      [field]: value,
    };

    return [
      ...current.filter(
        (item) =>
          !(
            item.risk_requirement === risk.requirement &&
            item.risk_category === risk.category
          )
      ),
      updated,
    ];
  });
}

async function saveRiskMitigation(risk: ProjectRisk) {
  if (!loadedProjectId) {
    setRiskMitigationError("Please save the project before tracking risks.");
    return;
  }

  const riskKey = `${risk.category}-${risk.requirement}`;
  const mitigation = riskMitigations.find(
    (item) =>
      item.risk_requirement === risk.requirement &&
      item.risk_category === risk.category
  );

  if (!mitigation) return;

  setSavingRiskKey(riskKey);
  setRiskMitigationError("");

  try {
    const response = await authenticatedFetch(
  `${API_BASE_URL}/projects/${loadedProjectId}/risk-mitigations`,
      {
        method: "PUT",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          risk_requirement: risk.requirement,
          risk_category: risk.category,
          status: mitigation.status,
          assigned_to: mitigation.assigned_to,
          mitigation_notes: mitigation.mitigation_notes,
        }),
      }
    );

    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.detail || "Unable to save risk mitigation.");
    }

    setRiskMitigations((current) =>
      current.map((item) =>
        item.risk_requirement === risk.requirement &&
        item.risk_category === risk.category
          ? data.mitigation
          : item
      )
    );
  } catch (error) {
    setRiskMitigationError(
      error instanceof Error
        ? error.message
        : "Unable to save risk mitigation."
    );
  } finally {
    setSavingRiskKey(null);
  }
}
async function submitReview() {
  if (!workspaceProject) {
    setError("Please select a project first.");
    return;
  }

  if (!reviewerName.trim() || !reviewComment.trim()) {
    setError("Enter reviewer name and feedback.");
    return;
  }

  setIsSubmittingReview(true);
  setError(null);

  try {
    const existingReview = reviews.find(
      (review) => review.id === editingReviewId
    );

    const isEditing = Boolean(existingReview);

    const url = isEditing
      ? `${API_BASE_URL}/projects/${workspaceProject.id}/reviews/${editingReviewId}`
      : `${API_BASE_URL}/projects/${workspaceProject.id}/reviews`;

    const response = await authenticatedFetch(url, {
      method: isEditing ? "PUT" : "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
  reviewer_name: reviewerName.trim(),
  comment: reviewComment.trim(),
  category: reviewCategory,
  rating: reviewRating,
  priority: reviewPriority,
  ...(isEditing
    ? { status: existingReview!.status }
    : {}),
}),
    });

    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.detail || "Unable to save review.");
    }

    setReviewerName("");
    setReviewComment("");
    setEditingReviewId(null);
    setReviewCategory("Suggestion");
setReviewRating(5);
setReviewPriority("Medium");

    await loadProjectReviews(workspaceProject.id);

    setCopyStatus(
      isEditing
        ? "Review updated successfully!"
        : "Review submitted successfully!"
    );
  } catch (error) {
    setError(
      error instanceof Error
        ? error.message
        : "Unable to submit review."
    );
  } finally {
    setIsSubmittingReview(false);
  }
}

async function updateReviewStatus(
  review: ProjectReview,
  status: ProjectReview["status"]
) {
  if (!workspaceProject) return;

  setError(null);

  try {
    const response = await authenticatedFetch(
  `${API_BASE_URL}/projects/${workspaceProject.id}/reviews/${review.id}`,
      {
        method: "PUT",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          reviewer_name: review.reviewer_name,
          comment: review.comment,
          status,
        }),
      }
    );

    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.detail || "Unable to update review status.");
    }

    await loadProjectReviews(workspaceProject.id);
    setCopyStatus("Review status updated!");
  } catch (error) {
    setError(
      error instanceof Error
        ? error.message
        : "Unable to update review status."
    );
  }
}

async function deleteReview(reviewId: string) {
  if (!workspaceProject) return;

  const confirmed = window.confirm(
    "Are you sure you want to delete this review?"
  );

  if (!confirmed) return;

  setError(null);
  try {
    const response = await authenticatedFetch(
      `${API_BASE_URL}/projects/${workspaceProject.id}/reviews/${reviewId}`,
      { method: "DELETE" }
    );

    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.detail || "Unable to delete review.");
    }

    await loadProjectReviews(workspaceProject.id);
    setCopyStatus("Review deleted successfully!");
  } catch (error) {
    setError(
      error instanceof Error
        ? error.message
        : "Unable to delete review."
    );
  }
}

async function deleteProject(projectId: string, name: string) {
  const confirmed = window.confirm(
    `Are you sure you want to delete "${name}"? This action cannot be undone.`
  );

  if (!confirmed) return;

  setDeletingProjectId(projectId);
  setError(null);

  try {
    const response = await authenticatedFetch(
  `${API_BASE_URL}/projects/${projectId}`,
  { method: "DELETE" }
);

    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.detail || "Unable to delete project.");
    }

    if (loadedProjectId === projectId) {
      setLoadedProjectId(null);
      setCopyStatus(
        "Project deleted. Your current work remains available as an unsaved draft."
      );
    } else {
      setCopyStatus("Project deleted successfully.");
    }

    await loadSavedProjects();
  } catch (error) {
    setError(
      error instanceof Error
        ? error.message
        : "Failed to delete project."
    );
  } finally {
    setDeletingProjectId(null);
  }
}

  function applyAnalysisResult(result: AnalysisResponse) {
    const filteredRequirements = getDisplayRequirements(
      result.requirements
    );

    setAnalysis(result);
    setBrief(buildProjectBrief(filteredRequirements));
    setChecklist(buildChecklist(filteredRequirements));
    setNextChecklistId(filteredRequirements.length);
  }

  async function copyText(text: string, label: string) {
    try {
      await navigator.clipboard.writeText(text);
      setCopyStatus(`${label} copied`);
      window.setTimeout(() => setCopyStatus(null), 2200);
    } catch {
      setError(`Could not copy the ${label.toLowerCase()}.`);
    }
  }

  function copyBrief() {
    if (!brief) return;
    void copyText(
      [
        "PROJECT BRIEF",
        "",
        "Project overview",
        brief.overview,
        "",
        "Confirmed requirements",
        brief.confirmedRequirements,
        "",
        "Scope notes",
        brief.scopeNotes,
        "",
        "Unresolved information",
        brief.unresolvedInformation,
      ].join("\n"),
      "Brief",
    );
  }

  function copyChecklist() {
    void copyText(
      ["DELIVERABLES CHECKLIST", "", ...checklist.map((item) => `${item.completed ? "[x]" : "[ ]"} ${item.text}`)].join("\n"),
      "Checklist",
    );
  }

 function copyQuestions() {
  if (!analysis) return;

  void copyText(
    [
      "CLARIFICATION QUESTIONS",
      "",
      ...prioritizeQuestions(analysis).map(
        ({ question, priority }, index) =>
          `${index + 1}. [${priority}] ${question}`
      ),
    ].join("\n"),
    "Questions"
  );
}

  async function handleAnalyze(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const trimmedRequest = request.trim();

    if (!trimmedRequest) {
      analysisRequestId.current += 1;
      resetAnalysisState();
      setError("Add a project request before analyzing it.");
      return;
    }

    const requestId = analysisRequestId.current + 1;
    analysisRequestId.current = requestId;
    setIsLoading(true);
    setError(null);
    resetAnalysisState();

    try {
      const response = await fetch(API_ENDPOINT, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ request: trimmedRequest }),
      });

      if (!response.ok) {
  throw new Error(
    "BriefReady is temporarily unable to analyze your request. Please try again in a moment."
  );
}


      const result: AnalysisResponse = await response.json();
      if (requestId === analysisRequestId.current) {
        applyAnalysisResult(result);
      }
    } catch (requestError) {
      if (requestId === analysisRequestId.current) {
        setError(
          requestError instanceof Error
            ? requestError.message
            : "We could not reach the analysis service. Please try again.",
        );
      }
    } finally {
      if (requestId === analysisRequestId.current) {
        setIsLoading(false);
      }
    }
  }


async function compareScopeChanges() {
  if (!scopeProjectId) {
    setScopeError("Please select a saved project.");
    return;
  }

  if (!updatedClientRequest.trim()) {
    setScopeError("Enter the new client changes.");
    return;
  }

  setIsComparingScope(true);
  setScopeError("");
  setScopeComparison(null);
  setScopeManualReview("");

  try {
    const projectResponse = await authenticatedFetch(
  `${API_BASE_URL}/projects/${scopeProjectId}`
);

    const projectData = await projectResponse.json();

    if (!projectResponse.ok) {
      throw new Error(
        projectData.detail || "Unable to load the selected project."
      );
    }

    const project = projectData.project as SavedProject;

    const originalRequirements = project.analysis.requirements.map(
      (item) => item.requirement
    );

   const comparisonResponse = await authenticatedFetch(
  `${API_BASE_URL}/compare-scope`,
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          original_requirements: originalRequirements,
          client_changes: updatedClientRequest.trim(),
        }),
      }
    );

   const comparisonData = await comparisonResponse.json();

   if (!comparisonResponse.ok) {
 if (comparisonResponse.status === 503) {
  setScopeManualReview(updatedClientRequest.trim());
  setScopeComparison(null);
  return;
}

  throw new Error(
    comparisonData.detail || "Unable to compare scope changes."
  );
}
    setScopeComparison(comparisonData.comparison);
  } catch (err) {
    setScopeError(
      err instanceof Error
        ? err.message
        : "Something went wrong during scope comparison."
    );
  } finally {
    setIsComparingScope(false);
  }
}



function detectScopeChanges(
  originalRequirements: Requirement[],
  updatedRequirements: Requirement[],
) {
  const stopWords = new Set([
    "the", "and", "for", "with", "from", "that", "this",
    "into", "will", "should", "must", "have", "has",
    "are", "was", "were", "can", "could", "would",
    "requirement", "feature", "functionality", "system",
    "platform", "project", "deliverable",
  ]);

  const normalize = (value: string) =>
    value
      .toLowerCase()
      .replace(/[^a-z0-9\s]/g, " ")
      .split(/\s+/)
      .filter((word) => word.length > 2 && !stopWords.has(word));

  const similarity = (first: string, second: string) => {
    const a = new Set(normalize(first));
    const b = new Set(normalize(second));

    if (!a.size || !b.size) return 0;

    const common = [...a].filter((word) => b.has(word)).length;
    const union = new Set([...a, ...b]).size;

    const jaccard = common / union;
    const overlap = common / Math.min(a.size, b.size);

    return Math.max(jaccard, overlap * 0.75);
  };

  const unmatched = new Set(
    originalRequirements.map((_, index) => index)
  );

  const added: Requirement[] = [];

  const modified: {
    original: Requirement;
    updated: Requirement;
  }[] = [];

  updatedRequirements.forEach((updated) => {
    let bestIndex = -1;
    let bestScore = 0;

    unmatched.forEach((index) => {
      const score = similarity(
        originalRequirements[index].requirement,
        updated.requirement
      );

      if (score > bestScore) {
        bestScore = score;
        bestIndex = index;
      }
    });

    if (bestIndex !== -1 && bestScore >= 0.35) {
      const original = originalRequirements[bestIndex];

      unmatched.delete(bestIndex);

      const originalWords = normalize(original.requirement).sort();
      const updatedWords = normalize(updated.requirement).sort();

      if (originalWords.join(" ") !== updatedWords.join(" ")) {
        modified.push({ original, updated });
      }
    } else {
      added.push(updated);
    }
  });

  const removed = [...unmatched].map(
    (index) => originalRequirements[index]
  );

  return { added, modified, removed };
}


  function updateBrief(field: keyof ProjectBrief, value: string) {
    setHasUnsavedChanges(true);
    setBrief((current) => current ? { ...current, [field]: value } : current);
  }

  function addChecklistItem() {
    setHasUnsavedChanges(true);
    setChecklist((current) => [
      ...current,
      { id: nextChecklistId, text: "", completed: false },
    ]);
    setNextChecklistId((current) => current + 1);
  }

  function updateChecklistItem(id: number, text: string) {
    setHasUnsavedChanges(true);
    setChecklist((current) => current.map((item) => item.id === id ? { ...item, text } : item));
  }

  function toggleChecklistItem(id: number) {
    setHasUnsavedChanges(true);
    setChecklist((current) => current.map((item) => item.id === id ? { ...item, completed: !item.completed } : item));
  }

  function deleteChecklistItem(id: number) {
    setHasUnsavedChanges(true);
    setChecklist((current) => current.filter((item) => item.id !== id));
  }
  if (authLoading) {
    return (
      <div className="app-shell">
        <main className="auth-container">
          <h1>BriefReady</h1>
          <p>Loading your workspace...</p>
        </main>
      </div>
    );
  }

  

if (!session) {
  return (
    <div className="app-shell">
      <main className="auth-container">
        <h1>BriefReady</h1>
        <p>Turn unclear requests into clear project briefs.</p>

        <p>Personal Workspace</p>

        <h2>
          {authMode === "login"
            ? "Welcome Back"
            : "Create Your Account"}
        </h2>

        <form onSubmit={handleAuth}>
          <label htmlFor="auth-email">Email</label>
          <input
            id="auth-email"
            type="email"
            value={authEmail}
            onChange={(e) => setAuthEmail(e.target.value)}
            required
            autoComplete="email"
          />

          <label htmlFor="auth-password">Password</label>
          <input
            id="auth-password"
            type="password"
            value={authPassword}
            onChange={(e) => setAuthPassword(e.target.value)}
            required
            minLength={6}
            autoComplete={
              authMode === "login"
                ? "current-password"
                : "new-password"
            }
          />

          {authError && <p role="alert">{authError}</p>}
          {authMessage && <p role="status">{authMessage}</p>}

          <button type="submit" disabled={isAuthenticating}>
            {isAuthenticating
              ? "Please wait..."
              : authMode === "login"
                ? "Login"
                : "Sign Up"}
          </button>
        </form>

        <button
          type="button"
          onClick={() => {
            setAuthMode(authMode === "login" ? "signup" : "login");
            setAuthError("");
            setAuthMessage("");
          }}
        >
          {authMode === "login"
            ? "Create a new account"
            : "Already have an account? Login"}
        </button>
      </main>
    </div>
  );
}
            


  return (
    <div className="app-shell">
      <header className="site-header">
        <a className="brand" href="/" aria-label="BriefReady home">
          <span className="brand-mark"><SparkleIcon /></span>
          <span>BriefReady</span>
        </a>
        <nav className="site-nav" aria-label="Main navigation">
  <button
    type="button"
    className={currentPage === "dashboard" ? "active" : ""}
    onClick={() => setCurrentPage("dashboard")}
  >
    {t("dashboard")}
  </button>

<button
  type="button"
  className="secondary-button"
  onClick={() => {
    setCurrentPage("workspace");
    setWorkspaceSection("overview");
  }}
>
  {t("backToWorkspace")}
</button>

  <span className="header-chip"><span /> {t("privateWorkspace")}</span>
  <div className="language-selector">
  <label htmlFor="language-select">
    {t("language")}
  </label>

  <select
    id="language-select"
    value={i18n.language}
    onChange={(event) => {
      void i18n.changeLanguage(event.target.value);
    }}
  >
    <option value="en">English</option>
    <option value="ta">தமிழ்</option>
    <option value="hi">हिन्दी</option>
    <option value="tanglish">Tanglish</option>
  </select>
</div>
</nav>
      </header>

      <main className="main-content">
        {currentPage === "dashboard" && (
  <>
        <section className="hero-section">
          <div className="eyebrow">
  <span /> {t("heroEyebrow")}
</div>

<h1>
  {t("heroTitle")} <em>{t("heroHighlight")}</em>
</h1>

<p className="hero-copy">
  {t("heroDescription")}
</p>
        </section>

        <section className="workspace-grid" id="workspace">
          <form className="request-panel panel" onSubmit={handleAnalyze}>
            <div className="panel-heading">
              <div>
<p className="section-kicker">01 / {t("projectRequest")}</p>
<h2>{t("understandProject")}</h2>
</div>
<span className="step-badge">{t("startHere")}</span>
</div>
<label htmlFor="project-request">{t("clientRequest")}</label>
            <textarea
              id="project-request"
              value={request}
              onChange={(event) => setRequest(event.target.value)}
             placeholder={t("clientRequestPlaceholder")}
              rows={9}
              disabled={isLoading}
            />
            <div className="input-footer">
              <span>{request.length} {t("characters")}</span>
              <button className="analyze-button" type="submit" disabled={isLoading}>
                {isLoading
  ? <><span className="spinner" /> {t("analyzing")}</>
  : <>{t("analyzeRequirements")} <ArrowIcon /></>}
              </button>
            </div>
            {error && <div className="error-message" role="alert">{error}</div>}
          </form>

 <aside className="guidance-panel" id="about">
  <div className="guidance-icon"><SparkleIcon /></div>
  <p className="section-kicker">{t("betterStartingPoint")}</p>
  <h2>{t("clarityBeforeMomentum")}</h2>
  <p>{t("guidanceDescription")}</p>
  <div className="guidance-rule" />
  <div className="guidance-tip">
    <span className="tip-number">01</span>
    <span>{t("guidanceTip")}</span>
  </div>
</aside>
        </section>
        </>

)}
        {currentPage === "workspace" && (
          <>
          {workspaceSection === "overview" && (
  <section className="workspace-overview">
    <div className="projects-section-header">
      <div>
       <p className="section-kicker">{t("yourWorkspace")}</p>
<h2>{t("projectManagement")}</h2>
<p>{t("projectManagementDescription")}</p>
      </div>
    </div>

    <div className="workspace-feature-grid">
  <button
    className="workspace-feature-card"
    onClick={() => setWorkspaceSection("projects")}
  >
    <span>01</span>
    <h3>{t("myProjects")}</h3>
    <p>{t("myProjectsDescription")}</p>
    <strong>{t("viewProjects")} →</strong>
  </button>

  <button
    className="workspace-feature-card"
    onClick={() => setWorkspaceSection("scope-changes")}
  >
    <span>02</span>
    <h3>{t("scopeChanges")}</h3>
    <p>{t("scopeChangesDescription")}</p>
    <strong>{t("compareScope")} →</strong>
  </button>

  <button
    className="workspace-feature-card"
    onClick={() => setWorkspaceSection("requirements")}
  >
    <span>03</span>
    <h3>{t("requirements")}</h3>
    <p>{t("requirementsDescription")}</p>
    <strong>{t("viewRequirements")} →</strong>
  </button>

  <button
    type="button"
    className="workspace-feature-card"
    onClick={() => setWorkspaceSection("team-reviews")}
  >
    <span>04</span>
    <h3>Team Reviews</h3>
    <p>Review project briefs, share feedback, and track approval status.</p>
    <strong>Open Reviews →</strong>
  </button>

    </div>
  </section>
)}     
{workspaceSection === "scope-changes" && (
  <section className="projects-section panel">
    <div className="projects-section-header">
      <div>
       <p className="section-kicker">{t("projectIntelligence")}</p>
<h2>{t("scopeChangeDetection")}</h2>
<p>{t("scopeChangeDescription")}</p>
      </div>
      <button
        type="button"
        className="secondary-button"
        onClick={() => setWorkspaceSection("overview")}
      >
        {t("backToWorkspace")}
      </button>
    </div>

    
<div className="scope-comparison-panel">
  <div className="scope-form-group">
   <label htmlFor="scope-project">{t("selectSavedProject")}</label>
    <select
      id="scope-project"
      value={scopeProjectId}
      onChange={(event) => {
        setScopeProjectId(event.target.value);
        setScopeComparison(null);
        setScopeError("");
      }}
    >
     <option value="">{t("chooseProject")}</option>
      {savedProjects.map((project) => (
        <option key={project.id} value={project.id}>
          {project.name}
        </option>
      ))}
    </select>
  </div>

  <div className="scope-form-group">
   <label htmlFor="updated-client-request">
  {t("updatedClientRequest")}
</label>
    <textarea
      id="updated-client-request"
      rows={8}
      value={updatedClientRequest}
      onChange={(event) =>
        setUpdatedClientRequest(event.target.value)
      }
      placeholder={t("updatedRequirementsPlaceholder")}
    />
  </div>

  <button
    type="button"
    className="analyze-button"
    onClick={() => void compareScopeChanges()}
    disabled={isComparingScope || !scopeProjectId || !updatedClientRequest.trim()}
  >
    {isComparingScope
  ? t("comparing")
  : t("compareScopeChanges")}
  </button>

  {scopeError && (
    <div className="error-message" role="alert">
      {scopeError}
    </div>
  )}
{scopeComparison && (() => {
  {scopeManualReview && (
  <div className="scope-results">
    <h3>Manual Scope Review Required</h3>
    <p>
      AI comparison is temporarily unavailable. Review the
      client's requested changes manually.
    </p>
    <p><strong>Client changes:</strong></p>
    <p>{scopeManualReview}</p>
  </div>
)}
  const changes = scopeComparison;
    return (
      <div className="scope-results">
        <h3>{t("scopeComparisonResults")}</h3>

        <div className="risk-summary">
          <div>
            <span>{t("added")}</span>
            <strong>{changes.added.length}</strong>
          </div>
          <div>
            <span>{t("modified")}</span>
            <strong>{changes.modified.length}</strong>
          </div>
          <div>
            <span>{t("removed")}</span>
            <strong>{changes.removed.length}</strong>
          </div>
        </div>

        <h4>{t("addedRequirements")}</h4>
        {changes.added.length === 0 ? (
          <p>{t("noAddedRequirements")}</p>
        ) : (
          changes.added.map((item, index) => (
            <p key={`added-${index}`}>+ {item}</p>
          ))
        )}

        <h4>{t("modifiedRequirements")}</h4>
        {changes.modified.length === 0 ? (
          <p>{t("noModifiedRequirements")}</p>
        ) : (
          changes.modified.map((item, index) => (
            <div key={`modified-${index}`}>
             <p><strong>{t("original")}</strong> {item.original}</p>
             <p><strong>{t("updated")}</strong> {item.updated}</p>
            </div>
          ))
        )}

        <h4>{t("removedRequirements")}</h4>
        {changes.removed.length === 0 ? (
          <p>{t("noRemovedRequirements")}</p>
        ) : (
          changes.removed.map((item, index) => (
            <p key={`removed-${index}`}>− {item}</p>
          ))
        )}
      </div>
    );
  })()}
</div>

  </section>
)}

{workspaceSection === "projects" && (
  <section className="projects-section panel" id="my-projects">
    <div className="projects-section-header">
      <div>
        <p className="section-kicker">Your workspace</p>
        <h2>My Projects</h2>
        <p>Continue working on projects you've already analyzed.</p>
      </div>

      <div className="projects-header-actions">
        {savedProjects.length > 0 && (
          <div className="project-search">
            <input
              type="search"
              value={projectSearch}
              onChange={(event) => setProjectSearch(event.target.value)}
              placeholder={t("searchProjectsPlaceholder")}
              aria-label="Search saved projects"
            />
          </div>
        )}

        <button
          type="button"
          className="secondary-button"
          onClick={() => void loadSavedProjects()}
        >
          Refresh projects
        </button>
      </div>
    </div>

    {savedProjects.length === 0 ? (
      <div className="projects-empty-state">
        <h3>No saved projects yet</h3>
        <p>Your saved project briefs will appear here.</p>
      </div>
    ) : filteredProjects.length === 0 ? (
      <div className="projects-empty-state">
        <h3>No matching projects found</h3>
        <p>Try searching with a different project name.</p>
      </div>
    ) : (
      <div className="saved-projects-grid">
        {filteredProjects.map((project) => (
          <article className="saved-project-card" key={project.id}>
            <div className="saved-project-icon">
              <SparkleIcon />
            </div>

            <h3>{project.name}</h3>

            <p>
              Last updated:{" "}
              {new Date(
                project.updated_at || project.created_at
              ).toLocaleString()}
            </p>

            <div className="project-card-actions">
              <button
                type="button"
                className="save-project-button"
                onClick={() => void openProject(project.id)}
              >
                Open Project <ArrowIcon />
              </button>

              <button
                type="button"
                className="delete-project-button"
                disabled={deletingProjectId === project.id}
                onClick={() => void deleteProject(project.id, project.name)}
              >
                {deletingProjectId === project.id ? "Deleting..." : "Delete"}
              </button>
            </div>
          </article>
        ))}
      </div>
    )}
  </section>
)}

{workspaceSection === "team-reviews" && (
  <section className="projects-section panel">
    <div className="projects-section-header">
      <div>
        <p className="section-kicker">COLLABORATION</p>
        <h2>Team Reviews & Approval</h2>
        <p>Collect feedback and track project review progress.</p>
      </div>
      <button
        type="button"
        className="secondary-button"
        onClick={() => setWorkspaceSection("overview")}
      >
        Back to Workspace
      </button>
    </div>

    <div className="scope-form-group">
      <label htmlFor="review-project">Select Project</label>
      <select
        id="review-project"
        value={workspaceProject?.id ?? ""}
        onChange={(event) =>
          void loadWorkspaceProject(event.target.value)
        }
      >
        <option value="">Choose a saved project</option>
        {savedProjects.map((project) => (
          <option key={project.id} value={project.id}>
            {project.name}
          </option>
        ))}
      </select>
    </div>

    {!workspaceProject ? (
      <div className="projects-empty-state">
        <h3>Select a project to review</h3>
        <p>Choose a saved project to submit or manage reviews.</p>
      </div>
    ) : (
      <>
        <h3>{workspaceProject.name}</h3>

        <form
          onSubmit={(event) => {
            event.preventDefault();
            void submitReview();
          }}
        >
          <div className="scope-form-group">
            <label htmlFor="reviewer-name">Reviewer Name</label>
            <input
              id="reviewer-name"
              value={reviewerName}
              onChange={(event) =>
                setReviewerName(event.target.value)
              }
              
              placeholder="Enter reviewer name"
              required
            />
          </div>

<div className="scope-form-group">
  <label htmlFor="review-category">Feedback Category</label>
  <select
    id="review-category"
    value={reviewCategory}
    onChange={(event) =>
      setReviewCategory(
        event.target.value as
          "Bug" | "Requirement" | "Design" | "Suggestion"
      )
    }
  >
    <option value="Bug">Bug</option>
    <option value="Requirement">Requirement</option>
    <option value="Design">Design</option>
    <option value="Suggestion">Suggestion</option>
  </select>
</div>

<div className="scope-form-group">
  <label htmlFor="review-rating">Feedback Rating</label>
  <select
    id="review-rating"
    value={reviewRating}
    onChange={(event) => setReviewRating(Number(event.target.value))}
  >
    <option value={1}>1 - Poor</option>
    <option value={2}>2 - Fair</option>
    <option value={3}>3 - Good</option>
    <option value={4}>4 - Very Good</option>
    <option value={5}>5 - Excellent</option>
  </select>
</div>

<div className="scope-form-group">
  <label htmlFor="review-priority">Feedback Priority</label>
  <select
    id="review-priority"
    value={reviewPriority}
    onChange={(event) =>
      setReviewPriority(event.target.value as "Low" | "Medium" | "High")
    }
  >
    <option value="Low">Low</option>
    <option value="Medium">Medium</option>
    <option value="High">High</option>
  </select>
</div>

          <div className="scope-form-group">
            <label htmlFor="review-comment">Comments & Suggestions</label>
            <textarea
              id="review-comment"
              value={reviewComment}
              onChange={(event) =>
                setReviewComment(event.target.value)
              }
              placeholder="Share your feedback about this project..."
              rows={4}
              required
            />
          </div>

          <button
            type="submit"
            className="save-project-button"
            disabled={isSubmittingReview}
          >
            {isSubmittingReview
              ? "Submitting..."
              : editingReviewId
                ? "Update Review"
                : "Submit Review"}
          </button>

          {editingReviewId && (
            <button
              type="button"
              className="secondary-button"
              onClick={() => {
                setEditingReviewId(null);
                setReviewerName("");
                setReviewComment("");
              }}
            >
              Cancel Edit
            </button>
          )}
        </form>

        <div className="projects-section-header">
          <div>

<div className="review-summary-grid">
  <div className="review-summary-card">
    <span>Total Reviews</span>
    <h3>{reviews.length}</h3>
  </div>

  <div className="review-summary-card approved">
    <span>Approved</span>
    <h3>{reviews.filter((r) => r.status === "Approved").length}</h3>
  </div>

  <div className="review-summary-card pending">
    <span>Pending</span>
    <h3>{reviews.filter((r) => r.status === "Pending").length}</h3>
  </div>

  <div className="review-summary-card changes">
    <span>Changes Requested</span>
    <h3>{reviews.filter((r) => r.status === "Changes Requested").length}</h3>
  </div>
</div>

<div className="review-progress">
  <div className="review-progress-heading">
    <strong>Approval Progress</strong>
    <span>
      {reviews.length > 0
        ? Math.round(
            (reviews.filter((r) => r.status === "Approved").length /
              reviews.length) * 100
          )
        : 0}%
    </span>
  </div>

  <div className="review-progress-track">
    <div
      className="review-progress-fill"
      style={{
        width: `${
          reviews.length > 0
            ? (reviews.filter((r) => r.status === "Approved").length /
                reviews.length) * 100
            : 0
        }%`,
      }}
    />
  </div>
</div>

            <h3>Review History</h3>
            <p>Previous comments and approval decisions.</p>
          </div>
        </div>

        {isLoadingReviews ? (
          <p>Loading reviews...</p>
        ) : reviews.length === 0 ? (
          <div className="projects-empty-state">
            <p>No reviews submitted yet.</p>
          </div>
        ) : (
          <div className="projects-list">
            {reviews.map((review) => (
              <article className="project-card" key={review.id}>
                <div className="projects-section-header">
                  <div>
                    <h3>{review.reviewer_name}</h3>
                    <p>
                      {new Date(review.created_at).toLocaleString()}
                    </p>
                  </div>
                  <select
                    aria-label={`Review status for ${review.reviewer_name}`}
                    value={review.status}
                    onChange={(event) =>
                      void updateReviewStatus(
                        review,
                        event.target.value as ProjectReview["status"]
                      )
                    }
                  >
                    <option value="Pending">Pending</option>
                    <option value="Approved">Approved</option>
                    <option value="Changes Requested">
                      Changes Requested
                    </option>
                  </select>
                </div>
<div className="review-feedback-details">
  <p>
    <strong>Category:</strong> {review.category || "Suggestion"}
  </p>
  <p>
    <strong>Rating:</strong> {"⭐".repeat(review.rating || 5)}
    {" "}({review.rating || 5}/5)
  </p>
  <p>
    <strong>Priority:</strong> {review.priority || "Medium"}
  </p>
</div>
                <p>{review.comment}</p>

                <div className="project-card-actions">
                  <button
                    type="button"
                    className="secondary-button"
                    onClick={() => {
                      setEditingReviewId(review.id);
                      setReviewerName(review.reviewer_name);
                      setReviewComment(review.comment);
                    }}
                  >
                    Edit
                  </button>

                  <button
                    type="button"
                    className="delete-project-button"
                    onClick={() => void deleteReview(review.id)}
                  >
                    Delete
                  </button>
                </div>
              </article>
            ))}
          </div>
        )}
      </>
    )}

    {error && (
      <div className="error-message" role="alert">
        {error}
      </div>
    )}

    {copyStatus && (
      <span className="copy-status" role="status">
        {copyStatus}
      </span>
    )}
  </section>
)}

{workspaceSection === "requirements" && (
  <section className="projects-section panel">
    <div className="projects-section-header">
      <div>
        <p className="section-kicker">{t("projectRequirements")}</p>
        <h2>{t("requirementsDeliverables")}</h2>
        <p>{t("manageBriefChecklist")}</p>
      </div>
      <button
        type="button"
        className="secondary-button"
        onClick={() => setWorkspaceSection("overview")}
      >
        Back to Workspace
      </button>
    </div>

    <div className="scope-form-group">
      <label htmlFor="requirements-project">{t("selectProject")}</label>
      <select
        id="requirements-project"
        value={workspaceProject?.id ?? ""}
        onChange={(event) =>
          void loadWorkspaceProject(event.target.value)
        }
      >
        <option value="">{t("chooseSavedProject")}</option>
        {savedProjects.map((project) => (
          <option key={project.id} value={project.id}>
            {project.name}
          </option>
        ))}
      </select>
    </div>

    {isLoadingWorkspaceProject ? (
      <p>{t("loadingProject")}</p>
    ) : !workspaceProject ? (
      <div className="projects-empty-state">
        <h3>{t("selectSavedProject")}</h3>
       <p>{t("viewEditRequirements")}</p>
      </div>
    ) : (
      <>
        <h3>{workspaceProject.name}</h3>

        <ProjectBriefPanel
          brief={workspaceProject.analysis._brief!}
          onChange={updateWorkspaceBrief}
          onCopy={() => {
            const brief = workspaceProject.analysis._brief;
            if (brief) {
              void copyText(
                [
                  "PROJECT BRIEF",
                  "",
                  "Project overview",
                  brief.overview,
                  "",
                  "Confirmed requirements",
                  brief.confirmedRequirements,
                  "",
                  "Scope notes",
                  brief.scopeNotes,
                  "",
                  "Unresolved information",
                  brief.unresolvedInformation,
                ].join("\n"),
                "Brief"
              );
            }
          }}
        />

        <ChecklistPanel
          items={workspaceProject.analysis._checklist ?? []}
          onAdd={addWorkspaceChecklistItem}
          onChange={updateWorkspaceChecklist}
          onToggle={toggleWorkspaceChecklist}
          onDelete={deleteWorkspaceChecklist}
          onCopy={() => {
            const items = workspaceProject.analysis._checklist ?? [];
            void copyText(
              [
                "DELIVERABLES CHECKLIST",
                "",
                ...items.map(
                  (item) =>
                    `${item.completed ? "[x]" : "[ ]"} ${item.text}`
                ),
              ].join("\n"),
              "Checklist"
            );
          }}
        />

        <button
          type="button"
          className="save-project-button"
          onClick={() => void saveWorkspaceProject()}
          disabled={isSavingWorkspaceProject}
        >
          {isSavingWorkspaceProject
  ? t("saving")
  : t("saveRequirements")}
        </button>
      </>
    )}

    {error && (
      <div className="error-message" role="alert">
        {error}
      </div>
    )}

    {copyStatus && (
      <span className="copy-status" role="status">
        {copyStatus}
      </span>
    )}
  </section>
)}


          </>
        )}

        {currentPage === "dashboard" && analysis && (
  <section
  ref={resultsRef}
  className="results-section"
  aria-live="polite"
>
    
<div className="results-header">
  <div>
    <p className="section-kicker">02 / Analysis results</p>
    <h2>Here’s what we found.</h2>
  </div>

  {analysis.analysis_source && (
    <span className="source-badge">
      {analysis.analysis_source === "gemini"
        ? "Gemini analysis"
        : "Rule-based analysis"}
    </span>
  )}

  {copyStatus && (
    <span className="copy-status" role="status">
      {copyStatus}
    </span>
  )}
</div>

<div className="save-project-panel">
  <div className="save-project-info">
    <p className="section-kicker">Project workspace</p>
    <h3>{loadedProjectId ? "Update your project" : "Save your project"}</h3>
    <p>Keep your analysis, brief and checklist available for later.</p>
  </div>

  <div className="save-project-controls">
  <label htmlFor="project-name">Project name</label>

  <input
    id="project-name"
    type="text"
    value={projectName}
    onChange={(event) => setProjectName(event.target.value)}
    placeholder={t("projectNamePlaceholder")}
    maxLength={100}
  />

  {hasUnsavedChanges && (
    <span className="unsaved-changes-indicator" role="status">
      Unsaved changes
    </span>
  )}

  <button
    type="button"
    className="save-project-button"
    onClick={() => void saveProject()}
    disabled={isSavingProject || !projectName.trim()}
  >
    {isSavingProject
      ? "Saving..."
      : loadedProjectId
        ? "Update Project"
        : "Save Project"}
  </button>
</div>
</div>


            
<div className="completion-score-card">
  <div>
    <span className="completion-score-label">
      REQUIREMENT COMPLETENESS
    </span>
    <strong>{completionScore}%</strong>
    <p>
      {confirmedCount} of {totalRequirementCount} requirements confirmed
    </p>
  </div>

  <div
    className="completion-score-track"
    role="progressbar"
    aria-label="Requirement completeness"
    aria-valuenow={completionScore}
    aria-valuemin={0}
    aria-valuemax={100}
  >
    <span style={{ width: `${completionScore}%` }} />
  </div>
</div>
<button
  type="button"
  className="export-pdf-button"
  onClick={handleExportPDF}
>
  Export PDF
</button>
            <RequestEvidencePanel
              request={analysis.original_request}
              selectedRequirement={
                selectedRequirementIndex === null
                  ? null
                  : displayRequirements[selectedRequirementIndex] ?? null
              }
              onClear={() => setSelectedRequirementIndex(null)}
            />
            <div className="requirements-grid">
              {displayRequirements.map((item, index) => (
                <RequirementCard
                  key={`${item.requirement}-${index}`}
                  item={item}
                  isSelected={selectedRequirementIndex === index}
                  onSelect={() => setSelectedRequirementIndex(index)}
                />
              ))}
            </div>
            <section className="risk-panel">
  <div className="risk-panel-header">
    <div>
      <p className="section-kicker">Project intelligence</p>
      <h2>Project Readiness & Risk Analysis</h2>
      <p>Understand what could delay or affect your project before work begins.</p>
    </div>

    <span className={`readiness-badge ${analysis.risk_analysis.readiness
  .toLowerCase()
  .replaceAll(" ", "-")}`}>
  {analysis.risk_analysis.readiness}
</span>

{analysis.risk_analysis.prediction_source && (
  <span className="source-badge">
    {analysis.risk_analysis.prediction_source === "Gemini AI"
      ? "AI Risk Prediction"
      : "Rule-based Risk Fallback"}
  </span>
)}
  </div>

  <div className="risk-summary">
    <div>
      <span>Total identified risks</span>
      <strong>{analysis.risk_analysis.total_risks}</strong>
    </div>
    <div>
      <span>High impact</span>
      <strong>
        {analysis.risk_analysis.risks.filter((risk) => risk.impact === "High").length}
      </strong>
    </div>
    <div>
      <span>Medium impact</span>
      <strong>
        {analysis.risk_analysis.risks.filter((risk) => risk.impact === "Medium").length}
      </strong>
    </div>
  </div>

  {analysis.risk_analysis.risks.length === 0 ? (
    <p className="no-risks-message">
      No significant project risks identified from the current requirements.
    </p>
  ) : (
    <div className="risk-list">
<div className="risk-mitigation-summary">
  <div className="risk-summary-card">
    <span>Open Risks</span>
    <strong>
      {riskMitigations.filter((item) => item.status === "Open").length}
    </strong>
  </div>

  <div className="risk-summary-card">
    <span>In Progress</span>
    <strong>
      {riskMitigations.filter((item) => item.status === "In Progress").length}
    </strong>
  </div>

  <div className="risk-summary-card">
    <span>Resolved</span>
    <strong>
      {riskMitigations.filter((item) => item.status === "Resolved").length}
    </strong>
  </div>
</div>      
{analysis.risk_analysis.risks.map((risk, index) => {
  const mitigation = riskMitigations.find(
    (item) =>
      item.risk_requirement === risk.requirement &&
      item.risk_category === risk.category
  );

  const riskKey = `${risk.category}-${risk.requirement}`;

  return (
    <article className="risk-card" key={`${risk.requirement}-${index}`}>
      <div className="risk-card-top">
        <div>
          <span className="risk-category">{risk.category}</span>
          <h3>{risk.requirement}</h3>
        </div>
        <span className={`risk-impact ${risk.impact.toLowerCase()}`}>
          {risk.impact} Impact
        </span>
      </div>

      <p>{risk.reason}</p>

      <div className="risk-action">
        <strong>Potential impact</strong>
        <p>{risk.potential_impact}</p>
      </div>

      <div className="risk-status">
        Requirement status: <strong>{risk.status}</strong>
      </div>

      <div className="risk-action">
        <strong>Recommended action</strong>
        <p>{risk.recommended_action}</p>
      </div>

      <div className="risk-mitigation-section">
        <h4>Risk Mitigation Tracker</h4>

        <div className="scope-form-group">
          <label>Mitigation Status</label>
          <select
            value={mitigation?.status ?? "Open"}
            onChange={(e) =>
              updateRiskMitigationDraft(risk, "status", e.target.value)
            }
            disabled={!loadedProjectId}
          >
            <option value="Open">Open</option>
            <option value="In Progress">In Progress</option>
            <option value="Resolved">Resolved</option>
          </select>
        </div>
        <div className="scope-form-group">
          <label>Mitigation Notes</label>
          <textarea
            placeholder={t("riskActionPlaceholder")}
            value={mitigation?.mitigation_notes ?? ""}
            onChange={(e) =>
              updateRiskMitigationDraft(
                risk,
                "mitigation_notes",
                e.target.value
              )
            }
            disabled={!loadedProjectId}
          />
        </div>

        <button
          type="button"
          className="save-project-button"
          onClick={() => void saveRiskMitigation(risk)}
          disabled={
            !loadedProjectId ||
            savingRiskKey === riskKey
          }
        >
          {savingRiskKey === riskKey
            ? "Saving..."
            : "Save Mitigation"}
        </button>

        {!loadedProjectId && (
          <p className="risk-mitigation-hint">
            Save this project first to manage its risks.
          </p>
        )}
      </div>
    </article>
  );
})}
</div>
)}
</section>


            {brief && (
              <ProjectBriefPanel
                brief={brief}
                onChange={updateBrief}
                onCopy={copyBrief}
              />
            )}

            <ChecklistPanel
              items={checklist}
              onAdd={addChecklistItem}
              onChange={updateChecklistItem}
              onToggle={toggleChecklistItem}
              onDelete={deleteChecklistItem}
              onCopy={copyChecklist}
            />

            <div className="questions-panel">
              <div className="questions-panel-header">
                <p className="section-kicker">Keep the conversation moving</p>
                <h2>Questions worth answering next.</h2>
                <button className="secondary-button" type="button" onClick={copyQuestions}>Copy questions</button>
              </div>
              <ol>
{analysis
  ? prioritizeQuestions(analysis).map(
      ({ question, priority }, index) => (
        <li key={`${question}-${index}`}>
          <span>{String(index + 1).padStart(2, "0")}</span>

          <span
            className={`question-priority ${priority
              .toLowerCase()
              .replaceAll(" ", "-")}`}
          >
            {priority}
          </span>

          <span className="question-text">{question}</span>
        </li>
      )
    )
  : null}
              </ol>
            </div>
          </section>
        )}
      </main>

      <footer className="site-footer">
        <span>BriefReady</span>
        <span>Make the brief the best part of the project.</span>
      </footer>
    </div>
  );

}
export default App;

