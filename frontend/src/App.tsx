import { useRef, useState, type FormEvent, type KeyboardEvent } from "react";


type RequirementStatus = "Confirmed" | "Unclear" | "Missing";

type RiskImpact = "High" | "Medium" | "Low";

type ProjectRisk = {
  requirement: string;
  category: string;
  impact: RiskImpact;
  status: RequirementStatus;
  reason: string;
  recommended_action: string;
};

type RiskAnalysis = {
  readiness: "Ready to Start" | "Needs Clarification" | "Not Ready";
  total_risks: number;
  risks: ProjectRisk[];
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
const API_ENDPOINT = "https://briefready-api-backend-66oo0pfu7-brief-ready3.vercel.app/analyze";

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
              placeholder="Add a checklist item"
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


function App() {
  const [request, setRequest] = useState("");
  const [analysis, setAnalysis] = useState<AnalysisResponse | null>(null);
  const [selectedRequirementIndex, setSelectedRequirementIndex] = useState<number | null>(null);
  const [brief, setBrief] = useState<ProjectBrief | null>(null);
  const [checklist, setChecklist] = useState<ChecklistItem[]>([]);
  const [nextChecklistId, setNextChecklistId] = useState(0);
  const [copyStatus, setCopyStatus] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const analysisRequestId = useRef(0);
  const resultsRef = useRef<HTMLElement | null>(null);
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
    void copyText(
      [
        "CLARIFICATION QUESTIONS",
        "",
        ...prioritizedQuestions.map(({ question, priority }, index) => `${index + 1}. [${priority}] ${question}`),
      ].join("\n"),
      "Questions",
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

  function updateBrief(field: keyof ProjectBrief, value: string) {
    setBrief((current) => current ? { ...current, [field]: value } : current);
  }

  function addChecklistItem() {
    setChecklist((current) => [
      ...current,
      { id: nextChecklistId, text: "", completed: false },
    ]);
    setNextChecklistId((current) => current + 1);
  }

  function updateChecklistItem(id: number, text: string) {
    setChecklist((current) => current.map((item) => item.id === id ? { ...item, text } : item));
  }

  function toggleChecklistItem(id: number) {
    setChecklist((current) => current.map((item) => item.id === id ? { ...item, completed: !item.completed } : item));
  }

  function deleteChecklistItem(id: number) {
    setChecklist((current) => current.filter((item) => item.id !== id));
  }

  return (
    <div className="app-shell">
      <header className="site-header">
        <a className="brand" href="/" aria-label="BriefReady home">
          <span className="brand-mark"><SparkleIcon /></span>
          <span>BriefReady</span>
        </a>
        <nav className="site-nav" aria-label="Main navigation">
          <a href="#workspace">Workspace</a>
          <a href="#about">How it works</a>
          <span className="header-chip"><span /> Private workspace</span>
        </nav>
      </header>

      <main className="main-content">
        <section className="hero-section">
          <div className="eyebrow"><span /> Project intelligence for better starts</div>
          <h1>Turn unclear requests into <em>clear project briefs.</em></h1>
          <p className="hero-copy">
            BriefReady helps you see what is clear, what needs context, and what
            to ask next before the work begins.
          </p>
        </section>

        <section className="workspace-grid" id="workspace">
          <form className="request-panel panel" onSubmit={handleAnalyze}>
            <div className="panel-heading">
              <div>
                <p className="section-kicker">01 / Project request</p>
                <h2>Understand your project.</h2>
              </div>
              <span className="step-badge">Start here</span>
            </div>
            <label htmlFor="project-request">Client request</label>
            <textarea
              id="project-request"
              value={request}
              onChange={(event) => setRequest(event.target.value)}
              placeholder="Paste your client's project request here..."
              rows={9}
              disabled={isLoading}
            />
            <div className="input-footer">
              <span>{request.length} characters</span>
              <button className="analyze-button" type="submit" disabled={isLoading}>
                {isLoading ? <><span className="spinner" /> Analyzing...</> : <>Analyze Requirements <ArrowIcon /></>}
              </button>
            </div>
            {error && <div className="error-message" role="alert">{error}</div>}
          </form>

          <aside className="guidance-panel" id="about">
            <div className="guidance-icon"><SparkleIcon /></div>
            <p className="section-kicker">A better starting point</p>
            <h2>Clarity before momentum.</h2>
            <p>
              A strong brief starts with the right questions. Separate what’s
              known from what still needs a decision.
            </p>
            <div className="guidance-rule" />
            <div className="guidance-tip">
              <span className="tip-number">01</span>
              <span>Include your goal, audience, and ideal outcome if you know them.</span>
            </div>
          </aside>
        </section>
{analysis && (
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
      {analysis.risk_analysis.risks.map((risk, index) => (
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

          <div className="risk-status">
            Requirement status: <strong>{risk.status}</strong>
          </div>

          <div className="risk-action">
            <strong>Recommended action</strong>
            <p>{risk.recommended_action}</p>
          </div>
        </article>
      ))}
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
                {prioritizedQuestions.map(({ question, priority }, index) => (
                  <li key={`${question}-${index}`}>
                    <span>{String(index + 1).padStart(2, "0")}</span>
                    <span className={`question-priority ${priority.toLowerCase().replaceAll(" ", "-")}`}>
                      {priority}
                    </span>
                    <span className="question-text">{question}</span>
                  </li>
                ))}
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
