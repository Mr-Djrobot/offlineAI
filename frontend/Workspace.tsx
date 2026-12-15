import React, { useEffect, useState } from "react";
import {
  Files,
  FlaskConical,
  CodeXml,
  Smartphone,
  ScanLine,
  ChartNoAxesCombined,
  LogOut,
  ChevronLeft,
  ArrowUpRight,
  Activity,
  Search,
  Database,
  CheckCheck,
  Play,
  FileText,
} from "lucide-react";
import { Brand, Studio, Extra, Audit } from "./Studio";
import { Workflow, Braces, Plug, Shield, ClipboardCheck } from "lucide-react";
import "./work.css";
import { WorkflowStudio, Live } from "./Workflow";
import { Banks } from "./Banks";
import {Explorer,Analytics} from "./Explorer";
import {Connections} from "./Connections";

type Req = {
  id: number;
  text: string;
  source: string;
  line: number;
  location?: string;
};
type Test = {
  origin?: string;
  id: number;
  req: number;
  step: string;
  kind: string;
  expected: string;
  approved: boolean;
  selector: string;
  amount: number | null;
  version: number;
  scripts?: Record<string, string>;
};
type Run = {
  sha256?: string;
  id: number;
  case: Test;
  at: number;
  status: string;
  button: string;
  actual: string;
  image: string;
  script: string;
  actor: string;
};
type State = Extra & {
  selenium?: boolean;
  inventory?: { name: string; platform: string; active: boolean }[];
  revision: number;
  requirements: Req[];
  cases: Test[];
  runs: Run[];
  repairs: { run: number }[];
  device: boolean;
  model: string | null;
};
type Result = { answer: string; refs: Req[]; mode: string };
const pages = [
  "Agent desk",
  "Requirements",
  "Test cases",
  "Automation",
  "Devices",
  "Repairs",
  "Reports",
  "Test data",
  "API studio",
  "Integrations",
  "Security",
  "Pilot checks",
  "Workflows",
  "Test explorer",
  "Offline models",
];
const icons = [
  Workflow,
  Files,
  Database,
  FlaskConical,
  CodeXml,
  Smartphone,
  ScanLine,
  ChartNoAxesCombined,
  Database,
  Braces,
  Plug,
  Shield,
  ClipboardCheck,
  Workflow,
  Files,
];
const percent = (n: number, d: number) =>
  d ? Math.round((100 * n) / d) + "%" : "—";
const date = (at: number) => new Date(at * 1000).toLocaleString();
function save(content: string, name: string) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([content], { type: "text/plain" }));
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

export function Workspace({
  project,
  name,
  back,
  logout,
  expired,
}: {
  project: { id: number; name: string };
  name: string;
  back: () => void;
  logout: () => void;
  expired: () => void;
}) {
  const [jobId, setJob] = useState("");
  const [page, go] = useState(12),
    [busy, wait] = useState(false),
    [err, error] = useState("");
  const [state, set] = useState<State>({
    revision: 0,
    requirements: [],
    cases: [],
    runs: [],
    repairs: [],
    model: null,
    device: false,
  });
  const [text, write] = useState(""),
    [source, file] = useState("Manual"),
    [query, ask] = useState(""),
    [result, show] = useState<Result>();
  const [documentData, setDocumentData] = useState("");
  const [device, pickDevice] = useState("");
  const [inspection, setInspection] = useState("");
  const [pick, choose] = useState(0),
    [lang, language] = useState("Playwright"),
    [frame, display] = useState(""),
    [live, stream] = useState(false);
  const [audit, review] = useState<Audit>();
  const refresh = () =>
    api("audit")
      .then(review)
      .catch((e) => error(String(e)));
  useEffect(() => {
    if (page === 10) void refresh();
  }, [page]);
  const [filter, find] = useState("");
  const { requirements: req, cases: tests, runs } = state;
  const approved = tests.filter((t) => t.approved),
    ready = approved.filter((t) => t.scripts);
  const selected = ready.find((t) => t.id === pick) || ready[0];
  const passed = runs.filter((r) => r.status === "Passed").length;
  const mapped = new Set(approved.map((t) => t.req));
  const gaps = req.filter((r) => !mapped.has(r.id));
  const history = [...runs].reverse();
  const repairs = history.filter(
    (r) =>
      r.status === "Locator missing" &&
      !state.repairs.some((p) => p.run === r.id),
  );
  const summary = {
    requirements: req.length,
    approved: approved.length,
    total: tests.length,
    covered: mapped.size,
    runs: runs.length,
    passed,
  };
  async function api(action: string, body?: object) {
    const response = await fetch(
      "/api/v1/projects/" + project.id + "/work/" + action,
      body
        ? {
            method: "POST",
            headers: {
              "Content-Type": "application/json",
              "X-Aegis": "portal",
            },
            body: JSON.stringify({ revision: state.revision, ...body }),
          }
        : {},
    );
    if (response.status === 401) expired();
    const data = await response.json();
    if (!response.ok) throw Error(data.detail);
    return data;
  }
  async function act(
    action: string,
    target = 0,
    extra: object = {},
    next = page,
  ) {
    wait(true);
    error("");
    try {
      if (action === "ask") {
        show(await api(action, { text: query }));
        return;
      }
      if (action === "run") {
        const reviewed = selected.scripts![lang];
        const bytes = await crypto.subtle.digest(
          "SHA-256",
          new TextEncoder().encode(reviewed),
        );
        const digest = Array.from(new Uint8Array(bytes), (v) =>
          v.toString(16).padStart(2, "0"),
        ).join("");
        const { job } = await api("run", { target, digest, language: lang });
        setJob(job);
        for (let i = 0; i < 180; i++) {
          const status = (await api("job?id=" + job)).status;
          if (status === "complete") break;
          if (status === "failed" || i === 179) {
            set(await api("state"));
            throw Error(
              "Job " +
                job +
                " is " +
                status +
                ". Check worker logs before retrying.",
            );
          }
          await new Promise((resolve) => setTimeout(resolve, 1000));
        }
      } else if (action !== "state") await api(action, { target, ...extra });
      set(await api("state"));
      if (action === "import" || action === "document") {
        setDocumentData("");
        write("");
        file("Manual");
        show(undefined);
      }
      if (action !== "state") go(next);
    } catch (e) {
      error(String(e));
    } finally {
      wait(false);
    }
  }
  useEffect(() => {
    void act("state");
  }, []);
  useEffect(() => {
    if (!live || page !== 4) return;
    let done = false,
      timer: number;
    async function poll() {
      try {
        const data = await api(device ? "screen" : "frame", { source: device });
        if (!done) {
          display(data.image);
          timer = window.setTimeout(poll, 1200);
        }
      } catch (e) {
        if (!done) {
          stream(false);
          error(String(e));
        }
      }
    }
    void poll();
    return () => {
      done = true;
      clearTimeout(timer);
    };
  }, [live, page, device]);
  function navigate(i: number) {
    go(i);
    error("");
    stream(false);
    display("");
    find("");
  }
  const open = (i: number) => (
    <button className="link" onClick={() => navigate(i)}>
      View all <ArrowUpRight size={15} />
    </button>
  );
  const metrics = [
    ["Requirements", req.length, "Source records", FileText, 1],
    [
      "Test cases",
      tests.length,
      approved.length + " approved",
      FlaskConical,
      2,
    ],
    [
      "Coverage",
      percent(mapped.size, req.length),
      mapped.size + " of " + req.length + " approved",
      CheckCheck,
      2,
    ],
    [
      "Pass rate",
      percent(passed, runs.length),
      runs.length + " browser runs",
      Activity,
      6,
    ],
  ] as const;
  const coverage = (
    <section>
      <h2>Requirement coverage {open(2)}</h2>
      <div className="ringbox">
        <div
          className="ring"
          style={{
            background:
              "conic-gradient(#544cdd " +
              (percent(mapped.size, req.length) === "—"
                ? "0%"
                : percent(mapped.size, req.length)) +
              ", #e9edf6 0)",
          }}
        >
          <strong>{percent(mapped.size, req.length)}</strong>
        </div>
        <div>
          <p>
            ● Approved <b>{mapped.size}</b>
          </p>
          <p>
            ○ Awaiting review{" "}
            <b>
              {gaps.filter((r) => tests.some((t) => t.req === r.id)).length}
            </b>
          </p>
          <p>
            ○ No draft{" "}
            <b>
              {gaps.filter((r) => !tests.some((t) => t.req === r.id)).length}
            </b>
          </p>
        </div>
      </div>
      <small>Drafts by test type · unique requirements</small>
      {["Functional", "Negative", "Boundary"].map((k) => {
        const count = new Set(
          tests.filter((t) => t.kind === k).map((t) => t.req),
        ).size;
        return (
          <div key={k} className="bar">
            {k}
            <span>
              {count} / {req.length}
            </span>
            <progress value={count} max={req.length || 1} />
          </div>
        );
      })}
    </section>
  );
  const records = (rows: Req[]) =>
    rows.map((r) => (
      <article key={r.id}>
        <div>
          <small>
            R{r.id} · {r.source} · {r.location || "line " + r.line}
          </small>
          <div>{r.text}</div>
        </div>
        <em className={mapped.has(r.id) ? "good" : ""}>
          {mapped.has(r.id)
            ? "Covered"
            : tests.some((t) => t.req === r.id)
              ? "Draft"
              : "Unmapped"}
        </em>
      </article>
    ));
  const runList = (
    <section>
      <h2>Execution history {page !== 6 && open(6)}</h2>
      {!runs.length && <p>No runs yet. Approve a transfer case to start.</p>}
      {history.slice(0, page === 6 ? 100 : 4).map((r) => (
        <details key={r.id}>
          <summary>
            #{r.id} · T{r.case.id} · {r.status} · {date(r.at)}
          </summary>
          <p>
            {r.actor} · v{r.case.version} · Expected {r.case.expected} ·
            Observed {r.actual || "no result"}
          </p>
          <img
            src={"data:image/png;base64," + r.image}
            alt="Browser run evidence"
          />
          <pre>{r.button}</pre>
          <p>
            {r.sha256
              ? "Compiled source SHA-256 " + r.sha256
              : "Legacy fixture run · script shown for reference"}
          </p>
          <pre>{r.script}</pre>
        </details>
      ))}
    </section>
  );
  return (
    <div className="work">
      <aside>
        <Brand />
        <button onClick={back}>
          <ChevronLeft /> All projects
        </button>
        {[12, 13, 0, 1, 2, 7, 8, 3, 4, 5, 6, 14, 9, 10, 11].map((i) => {
          const p = pages[i];
          const Icon = icons[i];
          return (
            <React.Fragment key={p}>
              {(
                {
                  12: "PLAN",
                  7: "AUTOMATE",
                  3: "EXECUTE",
                  5: "ANALYZE",
                  9: "GOVERN",
                } as Record<number, string>
              )[i] && (
                <small>
                  {
                    (
                      {
                        12: "PLAN",
                        7: "AUTOMATE",
                        3: "EXECUTE",
                        5: "ANALYZE",
                        9: "GOVERN",
                      } as Record<number, string>
                    )[i]
                  }
                </small>
              )}
              <button
                disabled={busy}
                className={page === i ? "active" : ""}
                onClick={() => navigate(i)}
              >
                <Icon />
                {p}
                {i === 5 && repairs.length > 0 && <b>{repairs.length}</b>}
              </button>
            </React.Fragment>
          );
        })}
        <footer>
          <span>{name}</span>
          <button onClick={logout}>
            <LogOut />
            Sign out
          </button>
        </footer>
      </aside>
      <div className="surface">
        <div className="crumb">
          <Database size={16} />
          {project.name} <span> / </span> {pages[page]}{" "}
          <em className="good">Local pilot · Synthetic sandbox</em>
        </div>
        <main className={page === 12 ? "wide" : ""}>
          {page !== 0 && page !== 12 && (
            <div className="line">
              <h1>{pages[page]}</h1>
            </div>
          )}{" "}
          {err && <p role="alert">{err}</p>}
          <fieldset disabled={busy}>
            {page===13&&<Explorer project={project}/>}
            {(page===4||page===14)&&<Connections pid={project.id} models={page===14} refresh={()=>act("state")}/>}
            {page===6&&<Analytics state={state} pid={project.id}/>}
            {page === 6 && (
              <div className="metrics">
                {metrics.map(([label, n, hint, Icon, i]) => (
                  <button key={label} onClick={() => navigate(i)}>
                    <Icon />
                    {label}
                    <strong>{n}</strong>
                    <span>{hint}</span>
                  </button>
                ))}
              </div>
            )}
            {page === 12 && (
              <WorkflowStudio
                pid={project.id}
                state={state}
                refresh={() =>
                  api("state")
                    .then(set)
                    .catch((e) => error(String(e)))
                }
                go={navigate}
              />
            )}
            {(page === 7 || page === 8) && (
              <Banks
                page={page}
                key={"banks" + page}
                pid={project.id}
                state={state}
                act={act}
              />
            )}
            {(page === 0 || (page >= 8 && page < 12)) && (
              <Studio
                key={page}
                page={page}
                state={state}
                navigate={navigate}
                act={act}
                save={save}
                busy={busy}
                pending={tests.length - approved.length}
                req={req.length}
                audit={audit}
                refresh={refresh}
              />
            )}{" "}
            {page === 1 && (
              <>
                <section>
                  <h2>Import requirements</h2>
                  <p>
                    PDF, DOCX, XLSX, CSV, JSON, YAML, TXT or Markdown · 4 MB ·
                    up to 200 source chunks
                  </p>
                  <input
                    type="file"
                    accept=".txt,.md,.pdf,.docx,.xlsx,.csv,.json,.yaml,.yml"
                    onChange={async (e) => {
                      const f = e.target.files?.[0];
                      if (!f) return;
                      setDocumentData("");
                      write("");
                      if (
                        f.size > 4194304 ||
                        !/[.](md|txt|pdf|docx|xlsx|csv|json|ya?ml)$/i.test(
                          f.name,
                        )
                      ) {
                        error("Choose a supported file under 4 MB.");
                        return;
                      }
                      file(f.name.slice(0, 120));
                      const reader = new FileReader();
                      reader.onload = () =>
                        setDocumentData(String(reader.result).split(",")[1]);
                      reader.readAsDataURL(f);
                    }}
                  />
                  <textarea
                    aria-label="Requirements"
                    value={text}
                    onChange={(e) => {
                      setDocumentData("");
                      write(e.target.value);
                      file("Manual");
                    }}
                    placeholder="Transfers from INR 1 to INR 10000 must be accepted."
                  />
                  <div className="actions">
                    <button
                      disabled={!text.trim() && !documentData}
                      onClick={() =>
                        documentData
                          ? act("document", 0, {
                              source,
                              document: documentData,
                            })
                          : act("import", 0, { source, text })
                      }
                    >
                      Import
                    </button>
                    <button
                      className="light"
                      onClick={() =>
                        act("import", 0, { source: "Transfer sandbox" })
                      }
                    >
                      Load transfer example
                    </button>
                  </div>
                </section>
                <section>
                  <h2>
                    <Search size={18} /> Search project knowledge
                  </h2>
                  <p>
                    {state.model
                      ? "Local inference · " + state.model
                      : state.semantic
                        ? "Local MiniLM semantic retrieval"
                        : "Keyword retrieval · No local model configured"}
                  </p>
                  <form
                    className="actions"
                    onSubmit={(e) => {
                      e.preventDefault();
                      void act("ask");
                    }}
                  >
                    <input
                      aria-label="Question"
                      value={query}
                      onChange={(e) => ask(e.target.value)}
                      placeholder="Search for transfer limits"
                      required
                    />
                    <button>Search</button>
                  </form>
                  {result && (
                    <>
                      <p>{result.mode}</p>
                      {result.answer && <p>{result.answer}</p>}
                      {result.refs.length ? (
                        records(result.refs)
                      ) : (
                        <p>No matching lines.</p>
                      )}
                    </>
                  )}
                </section>
                <section>
                  <h2>
                    Sources · {req.length}
                    <button
                      disabled={!req.length}
                      onClick={() => act("design", 0, {}, 2)}
                    >
                      Design cases
                    </button>
                  </h2>
                  {records(req)}
                </section>
              </>
            )}
            {page === 2 && (
              <section>
                <h2>
                  Review drafts{" "}
                  <button onClick={() => act("design")}>
                    Design new cases
                  </button>
                </h2>
                <p>
                  Verify every model or template suggestion before approval.
                  Manual cases need project-specific steps and expected results.
                </p>
                <input
                  type="search"
                  placeholder="Filter by requirement, type or status"
                  value={filter}
                  onChange={(e) => find(e.target.value)}
                />
                {!tests.length && (
                  <button onClick={() => navigate(1)}>Add requirements</button>
                )}
                {tests
                  .filter((t) =>
                    (
                      "R" +
                      t.req +
                      " " +
                      req[t.req - 1].text +
                      " " +
                      t.kind +
                      " " +
                      (t.approved ? "Approved" : "Draft")
                    )
                      .toLowerCase()
                      .includes(filter.toLowerCase()),
                  )
                  .map((t) => (
                    <article key={t.id}>
                      <div>
                        <small>
                          T{t.id} · R{t.req} · {t.kind} ·{" "}
                          {t.amount === null ? "Manual" : t.selector} ·{" "}
                          {t.origin || "Template"}
                        </small>
                        <h3>
                          {t.step} → {t.expected}
                        </h3>
                        <p>{req[t.req - 1].text}</p>
                        {!t.approved && t.amount === null && (
                          <form
                            className="actions"
                            onSubmit={(e) => {
                              e.preventDefault();
                              void act(
                                "edit",
                                t.id,
                                Object.fromEntries(
                                  new FormData(e.currentTarget),
                                ),
                              );
                            }}
                          >
                            <input
                              name="source"
                              aria-label="Steps"
                              defaultValue={t.step}
                              maxLength={120}
                            />
                            <input
                              name="text"
                              aria-label="Expected"
                              defaultValue={t.expected}
                              maxLength={800}
                            />
                            <button>Save</button>
                          </form>
                        )}
                        {!t.approved &&
                          t.amount !== null &&
                          t.selector === "#submit-transfer" && (
                            <button
                              className="link"
                              onClick={() => act("legacy", t.id)}
                            >
                              Use old locator for repair demo
                            </button>
                          )}
                      </div>
                      {t.approved ? (
                        <em className="good">Approved</em>
                      ) : (
                        <button onClick={() => act("approve", t.id)}>
                          Approve
                        </button>
                      )}
                    </article>
                  ))}
              </section>
            )}
            {page === 3 && (
              <section>
                <h2>Transfer sandbox</h2>
                {jobId && <Live job={jobId} key={jobId} pid={project.id} />}
                {!ready.length ? (
                  <>
                    <p>
                      Approve a numeric transfer example to generate scripts.
                    </p>
                    <button onClick={() => navigate(2)}>Review cases</button>
                  </>
                ) : (
                  <>
                    <select
                      aria-label="Case"
                      value={selected.id}
                      onChange={(e) => choose(+e.target.value)}
                    >
                      {ready.map((t) => (
                        <option key={t.id} value={t.id}>
                          T{t.id} · {t.step} → {t.expected}
                        </option>
                      ))}
                    </select>
                    <div className="actions">
                      {["Playwright", "Selenium"].map((l) => (
                        <button
                          key={l}
                          className={lang === l ? "" : "light"}
                          onClick={() => language(l)}
                        >
                          {l}
                        </button>
                      ))}
                    </div>
                    <pre>{selected.scripts![lang]}</pre>
                    <div className="actions">
                      <button
                        onClick={() =>
                          save(
                            selected.scripts![lang],
                            lang === "Playwright"
                              ? "transfer.spec.ts"
                              : "TransferTest.java",
                          )
                        }
                      >
                        Download
                      </button>
                      {(lang === "Playwright" || state.selenium) && (
                        <button onClick={() => act("run", selected.id, {}, 6)}>
                          <Play size={16} /> Approve & run locally
                        </button>
                      )}
                    </div>
                    <p>
                      The worker verifies the approved source, compiles it and
                      runs it on the local transfer form.{" "}
                      {!state.selenium &&
                        "Java execution requires a provisioned Selenium worker."}
                    </p>
                  </>
                )}
              </section>
            )}
            {page === 4 && (
              <section>
                <h2>Appium device lab</h2>
                {state.inventory?.map((d) => (
                  <article key={d.name}>
                    <strong>
                      {d.name} · {d.platform}
                    </strong>
                    {d.active ? (
                      <div className="actions">
                        <button
                          onClick={() => {
                            pickDevice(d.name);
                            stream(true);
                          }}
                        >
                          Watch
                        </button>
                        <button
                          onClick={async () => {
                            try {
                              const r = await api("inspect", {
                                source: d.name,
                              });
                              setInspection(
                                d.name +
                                  (r.passed
                                    ? " · check passed"
                                    : " · unexpected text"),
                              );
                            } catch (e) {
                              error(String(e));
                            }
                          }}
                        >
                          Run assigned check
                        </button>
                        <button
                          onClick={() => {
                            stream(false);
                            display("");
                            pickDevice("");
                            void act("release", 0, { source: d.name });
                          }}
                        >
                          Release
                        </button>
                      </div>
                    ) : (
                      <button
                        onClick={() => act("reserve", 0, { source: d.name })}
                      >
                        Reserve
                      </button>
                    )}
                  </article>
                ))}
                {inspection && <p>{inspection}</p>}
                {!state.inventory?.length && (
                  <>
                    <p>
                      {state.device
                        ? "Reserved session configured · local Appium"
                        : "No device connected. Assign a local Appium session to this account to view screenshots."}
                    </p>
                    <button
                      disabled={!state.device}
                      onClick={() => stream(!live)}
                    >
                      {live ? "Stop viewing" : "View screen"}
                    </button>
                  </>
                )}
                {device && live && (
                  <button
                    onClick={() => {
                      stream(false);
                      display("");
                    }}
                  >
                    Stop viewing
                  </button>
                )}
                {frame && (
                  <img
                    alt="Device frame"
                    src={"data:image/png;base64," + frame}
                  />
                )}
              </section>
            )}
            {page === 5 && (
              <section>
                <h2>Locator review</h2>
                <p>
                  {state.repairs.length} changes approved. Assertions are
                  preserved. Re-run from Automation after approval.
                </p>
                {!repairs.length && (
                  <p>
                    No pending repairs. Choose the old locator on a transfer
                    draft to exercise this flow.
                  </p>
                )}
                {repairs.map((r) => (
                  <div key={r.id}>
                    <h3>
                      Run #{r.id} · T{r.case.id} · {r.case.expected}
                    </h3>
                    <pre>{r.button}</pre>
                    <p>#send → #submit-transfer</p>
                    <button
                      onClick={() => {
                        choose(r.case.id);
                        language("Playwright");
                        void act("repair", r.case.id, {}, 3);
                      }}
                    >
                      Approve locator change
                    </button>
                  </div>
                ))}
              </section>
            )}
            {page === 6 && (
              <>
                <div className="grid">
                  {coverage}
                  <section>
                    <h2>Failure impact</h2>
                    {["Assertion failed", "Locator missing"].map((status) => (
                      <article key={status}>
                        {status}
                        <strong>
                          {runs.filter((r) => r.status === status).length}
                        </strong>
                      </article>
                    ))}
                    <p>Repeated failures by case</p>
                    {tests.map((t) => {
                      const n = runs.filter(
                        (r) => r.case.id === t.id && r.status !== "Passed",
                      ).length;
                      return n > 1 ? (
                        <p key={t.id}>
                          T{t.id} · R{t.req} · {n} failures
                        </p>
                      ) : null;
                    })}
                    <button
                      onClick={() =>
                        save(
                          JSON.stringify(
                            { project, summary, ...state },
                            null,
                            2,
                          ),
                          "quality-report.json",
                        )
                      }
                    >
                      Export report
                    </button>
                  </section>
                </div>
                {runs.length > 0 && (
                  <section>
                    <h2>Run trend · last 20</h2>
                    <div className="trend">
                      {runs.slice(-20).map((r) => (
                        <span
                          key={r.id}
                          title={r.status + " · " + date(r.at)}
                          className={r.status === "Passed" ? "pass" : "fail"}
                        >
                          #{r.id} {r.status === "Passed" ? "✓" : "×"}
                        </span>
                      ))}
                    </div>
                    <p>✓ Passed · × Failed · oldest to newest</p>
                  </section>
                )}
                {runList}
                <section>
                  <h2>Coverage gaps · {gaps.length}</h2>
                  {records(gaps)}
                </section>
              </>
            )}
          </fieldset>
        </main>
      </div>
    </div>
  );
}
