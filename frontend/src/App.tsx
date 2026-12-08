import { useRef, useState, type FormEvent, type KeyboardEvent } from "react";

type RequirementStatus = "Confirmed" | "Unclear" | "Missing";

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
  const confirmed = requirements.filter((item) => item.status === "Confirmed");
  const unresolved = requirements.filter((item) => item.status !== "Confirmed");

  return {
    overview: confirmed.length
      ? `This project covers ${confirmed.map((item) => item.requirement).join(", ")}.`
      : "No requirements are confirmed yet. To be confirmed.",
    confirmedRequirements: confirmed.length
      ? confirmed
          .map((item) => `- ${item.requirement}${item.evidence ? `: ${item.evidence}` : ""}`)
          .join("\n")
      : "No confirmed requirements yet.",
    scopeNotes: "Only the confirmed requirements are included as committed scope. Additional scope is To be confirmed.",
    unresolvedInformation: unresolved.length
      ? unresolved.map((item) => `${item.requirement}: To be confirmed`).join("\n")
      : "No unresolved requirements.",
  };
}

function buildChecklist(requirements: Requirement[]): ChecklistItem[] {
  return requirements
    .filter((item) => item.status === "Confirmed")
    .map((item, index) => ({
      id: index,
      text: item.requirement,
      completed: false,
    }));
}

// Vite proxies this path to http://127.0.0.1:8000/analyze during development.
const API_ENDPOINT = "/api/analyze";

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
    <section className="editable-panel brief-panel" aria-labelledby="brief-heading">
      <div className="editable-panel-header">
        <div>
          <p className="section-kicker">03 / Project brief</p>
          <h2 id="brief-heading">A working brief you can refine.</h2>
        </div>
        <button className="secondary-button" type="button" onClick={onCopy}>Copy brief</button>
      </div>
      <div className="brief-fields">
        <label>
          <span>Project overview</span>
          <textarea
            value={brief.overview}
            onChange={(event) => onChange("overview", event.target.value)}
            rows={3}
          />
        </label>
        <label>
          <span>Confirmed requirements</span>
          <textarea
            value={brief.confirmedRequirements}
            onChange={(event) => onChange("confirmedRequirements", event.target.value)}
            rows={5}
          />
        </label>
        <label>
          <span>Scope notes</span>
          <textarea
            value={brief.scopeNotes}
            onChange={(event) => onChange("scopeNotes", event.target.value)}
            rows={3}
          />
        </label>
        <label>
          <span>Unresolved information</span>
          <textarea
            value={brief.unresolvedInformation}
            onChange={(event) => onChange("unresolvedInformation", event.target.value)}
            rows={4}
          />
        </label>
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
  const prioritizedQuestions = analysis ? prioritizeQuestions(analysis) : [];

  function resetAnalysisState() {
    setAnalysis(null);
    setSelectedRequirementIndex(null);
    setBrief(null);
    setChecklist([]);
    setNextChecklistId(0);
    setCopyStatus(null);
  }

  function applyAnalysisResult(result: AnalysisResponse) {
    setAnalysis(result);
    setBrief(buildProjectBrief(result.requirements));
    setChecklist(buildChecklist(result.requirements));
    setNextChecklistId(result.requirements.length);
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
        throw new Error(`The analysis request failed (${response.status}).`);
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
          <section className="results-section" aria-live="polite">
            <div className="results-header">
              <div>
                <p className="section-kicker">02 / Analysis results</p>
                <h2>Here’s what we found.</h2>
              </div>
              {analysis.analysis_source && (
                <span className="source-badge">
                  {analysis.analysis_source === "gemini" ? "Gemini analysis" : "Rule-based analysis"}
                </span>
              )}
              {copyStatus && <span className="copy-status" role="status">{copyStatus}</span>}
            </div>

            <RequestEvidencePanel
              request={analysis.original_request}
              selectedRequirement={
                selectedRequirementIndex === null
                  ? null
                  : analysis.requirements[selectedRequirementIndex] ?? null
              }
              onClear={() => setSelectedRequirementIndex(null)}
            />
            <div className="requirements-grid">
              {analysis.requirements.map((item, index) => (
                <RequirementCard
                  key={`${item.requirement}-${index}`}
                  item={item}
                  isSelected={selectedRequirementIndex === index}
                  onSelect={() => setSelectedRequirementIndex(index)}
                />
              ))}
            </div>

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
