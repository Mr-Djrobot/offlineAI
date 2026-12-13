import React, { useEffect, useState } from "react";
import { applyNodeChanges } from "@xyflow/system";
import {
  ReactFlow,
  Background,
  Controls,
  MiniMap,
  Handle,
  Position,
  MarkerType,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import {
  Play,
  ShieldCheck,
  CodeXml,
  ClipboardCheck,
  MonitorPlay,
  ChartNoAxesCombined,
  Flag,
  Database,
  Braces,
  FileSearch,
  FlaskConical,
  Split,
  Wrench,
  Bug,
  ScanLine,
  ShieldAlert,
  ListChecks,
  Plus,
  Check,
  Save,
} from "lucide-react";
import { DatasetEditor } from "./Banks";
const glyph: any = {
  trigger: Play,
  security: ShieldCheck,
  automation: CodeXml,
  gate: ClipboardCheck,
  execute: MonitorPlay,
  risk: ChartNoAxesCombined,
  end: Flag,
  data: Database,
  api: Braces,
  requirements: FileSearch,
  design: FlaskConical,
  condition: Split,
  heal: Wrench,
  defect: Bug,
  coverage: ScanLine,
  edge: ShieldAlert,
  quality: ListChecks,
};
const templates: Record<string, string> = {
  "Daily transfer regression": "security automation gate execute defect risk",
  "All agents · Banking assurance":
    "security requirements design edge coverage data api automation gate execute heal defect risk quality",
  "Requirements to cases": "requirements design edge coverage",
  "Coverage review": "coverage condition quality",
  "Data preparation": "data gate",
  "API resilience": "api condition",
  "Repair review": "heal gate",
  "Release assessment": "defect risk quality",
  "Blank workflow": "",
};
type Step = {
  id: string;
  role: string;
  x: number;
  y: number;
  label?: string;
  case?: number;
  language?: string;
  policy?: string;
  focus?: string;
  dataset?: any;
  rule?: string;
  expiry?: number;
  threshold?: number;
};
type Graph = {
  name: string;
  nodes: Step[];
  edges: string[][];
  headed: boolean;
  release: string;
};
function arrange(nodes: Step[]) {
  return nodes.map((n, i) => ({
    ...n,
    x: i % 4 === 1 || i % 4 === 2 ? 257 : 0,
    y: Math.floor(i / 2) * 124,
  }));
}
function template(name = Object.keys(templates)[0]): Graph {
  const nodes = arrange(
    ("trigger " + templates[name] + " end")
      .split(" ")
      .filter(Boolean)
      .map((role, i) => ({
        role,
        id: "n" + i,
        x: 0,
        y: 0,
        ...(role === "condition"
          ? {
              rule: name.startsWith("API")
                ? "API passed"
                : "Coverage threshold",
            }
          : {}),
      })),
  );
  return {
    name,
    nodes,
    edges: nodes.slice(1).map((n, i) => [nodes[i].id, n.id]),
    headed: false,
    release: "Working release",
  };
}
function Icon({ role }: { role: string }) {
  const I = glyph[role];
  return (
    <span className={"symbol " + role}>
      <I size={17} />
    </span>
  );
}
function Tile({ data: d }: any) {
  return (
    <div className={"tile " + (d.chosen ? "chosen" : "")}>
      {d.role !== "trigger" && <Handle type="target" position={d.input} />}
      <Icon role={d.role} />
      <div>
        <strong>{d.title}</strong>
        <small>{d.note}</small>
      </div>
      {d.role !== "end" && <Handle type="source" position={d.output} />}
    </div>
  );
}
const types = { agent: Tile };
async function request(url: string, body?: any) {
  const r = await fetch(
    url,
    body
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-Aegis": "portal" },
          body: JSON.stringify(body),
        }
      : {},
  );
  const data = await r.json();
  if (!r.ok)
    throw Error(
      typeof data.detail === "string"
        ? data.detail
        : JSON.stringify(data.detail),
    );
  return data;
}
export function Live({ pid, job }: { pid: number; job: string }) {
  const [frame, set] = useState<any>({});
  useEffect(() => {
    let closed = false,
      t = 0;
    async function poll() {
      try {
        const f = await request(
          "/api/v1/projects/" + pid + "/work/job?id=" + job,
        );
        if (closed) return;
        set(f);
        if (["running", "queued"].includes(f.status))
          t = window.setTimeout(poll, 300);
      } catch (e) {
        if (!closed) set({ action: String(e) });
      }
    }
    void poll();
    return () => {
      closed = true;
      clearTimeout(t);
    };
  }, [pid, job]);
  return (
    <div className="feed">
      <b>
        Edge · {frame.status || "Connecting"} ·{" "}
        {frame.action || "Preparing browser"}
      </b>
      {frame.image && (
        <img alt="Browser step" src={"data:image/png;base64," + frame.image} />
      )}
    </div>
  );
}
const active = ["Queued", "Running", "Waiting for approval"];
export function WorkflowStudio({ pid, state, refresh, go }: any) {
  const url = "/api/v1/projects/" + pid + "/pipelines/";
  const [library, load] = useState<any>(),
    [graph, set] = useState(template),
    [sel, select] = useState("n2"),
    [id, choose] = useState(""),
    [message, tell] = useState(""),
    [busy, wait] = useState(false),
    [mode, view] = useState("Canvas"),
    [rid, watch] = useState(""),
    [run, report] = useState<any>(),
    [comment, write] = useState(""),
    [query, search] = useState(""),
    [mins, interval] = useState(1440),
    [epoch, reset] = useState(0);
  useEffect(() => {
    if (state.model === "llama.cpp" && !id && !library?.flows.length)
      set((g) => ({
        ...g,
        nodes: g.nodes.map((x) =>
          x.role === "risk" && !x.policy ? { ...x, policy: "local" } : x,
        ),
      }));
  }, [state.model]);
  const list = () =>
    request(url + "list").then((d) => {
      load(d);
      return d;
    });
  function open(g: Graph, key = "") {
    set(g);
    choose(key);
    select(g.nodes.find((n) => n.role === "automation")?.id || g.nodes[0]?.id);
    reset((v) => v + 1);
    tell("");
    view("Canvas");
  }
  useEffect(() => {
    list()
      .then((d) => {
        const f =
          d.flows.find((v: any) => v.id === localStorage.getItem(url)) ||
          d.flows[0];
        if (f) open(f.draft, f.id);
        const r = d.runs.find((x: any) => active.includes(x.status));
        if (r) {
          watch(r.id);
          view("Runs");
        }
      })
      .catch((e) => tell(String(e)));
  }, [pid]);
  useEffect(() => {
    if (!rid) return;
    let closed = false,
      t = 0;
    report(undefined);
    write("");
    async function poll() {
      try {
        const r = await request(url + "detail?id=" + rid);
        if (closed) return;
        report(r);
        if (active.includes(r.status))
          t = window.setTimeout(
            poll,
            r.status === "Waiting for approval" ? 1500 : 400,
          );
        else {
          refresh();
          await list();
        }
      } catch (e) {
        tell(String(e));
      }
    }
    void poll();
    return () => {
      closed = true;
      clearTimeout(t);
    };
  }, [rid, epoch]);
  if (!library) return <p>{message || "Loading workflow library…"}</p>;
  const { roles, flows, runs } = library;
  const flow = flows.find((f: any) => f.id === id),
    version = flow?.versions.length || 0;
  const dirty = JSON.stringify(graph) !== JSON.stringify(flow?.draft);
  const published =
    version > 0 &&
    JSON.stringify(graph) === JSON.stringify(flow.versions[version - 1].graph);
  const { nodes, edges } = graph,
    n = nodes.find((x) => x.id === sel);
  const name = (x: Step) => x.label || roles[x.role][0];
  const edit = (p: Partial<Graph>) => {
    set({ ...graph, ...p });
    tell("");
  };
  function patch(p: Partial<Step>) {
    edit({ nodes: nodes.map((x) => (x === n ? { ...x, ...p } : x)) });
  }
  function insert(role: string) {
    const index = Math.max(
        0,
        nodes.findIndex((x) => x.role === "end"),
      ),
      key = crypto.randomUUID(),
      end = nodes[index]?.id,
      prev = edges.find((e) => e[1] === end);
    edit({
      nodes: arrange([
        ...nodes.slice(0, index),
        { role, id: key, x: 0, y: 0 },
        ...nodes.slice(index),
      ]),
      edges: prev
        ? [...edges.filter((e) => e !== prev), [prev[0], key], [key, end]]
        : edges,
    });
    select(key);
    reset((x) => x + 1);
  }
  function connect(a: string, b: string) {
    if (a && b && a !== b && !edges.some((e) => e[0] === a && e[1] === b))
      edit({ edges: [...edges, [a, b]] });
  }
  async function act(action: string, every = 0) {
    let savedId = "";
    wait(true);
    tell("");
    try {
      let ref = { flow: id, revision: flow?.revision || 0 };
      if (action === "validate") {
        const d = await request(url + action, { graph });
        tell(
          "Ready · " +
            d.steps.length +
            " steps checked against project revision " +
            d.revision,
        );
        return;
      }
      if (["save", "publish"].includes(action) && dirty) {
        const d = await request(url + "save", { ...ref, graph });
        ref = { flow: d.id, revision: d.revision };
        savedId = d.id;
        choose(d.id);
        localStorage.setItem(url, d.id);
      }
      if (action !== "save") {
        const d = await request(url + action, {
          ...ref,
          version,
          every,
          run: rid,
          key: action === "run" ? crypto.randomUUID() : run?.current,
          comment,
        });
        if (action === "run") {
          watch(d.id);
          view("Runs");
        }
        if (["approve", "reject", "cancel"].includes(action)) {
          report(undefined);
          reset((x) => x + 1);
        }
      }
      tell(
        (
          {
            save: "Draft saved",
            publish: "Version published · schedule paused",
            schedule: every ? "Schedule enabled" : "Schedule paused",
          } as any
        )[action] || "",
      );
    } catch (e) {
      tell(String(e));
    } finally {
      await list()
        .then((d) => {
          if (savedId) {
            const saved = d.flows.find((f: any) => f.id === savedId);
            if (saved) set(saved.draft);
          }
        })
        .catch((e) => tell(String(e)));
      wait(false);
    }
  }
  function side(x: Step, out: boolean) {
    const link = edges.find((e) => e[out ? 0 : 1] === x.id),
      other = nodes.find((v) => v.id === link?.[out ? 1 : 0]);
    return other && other.y === x.y
      ? other.x > x.x
        ? Position.Right
        : Position.Left
      : out
        ? Position.Bottom
        : Position.Top;
  }
  const visual = nodes.map((x) => ({
    id: x.id,
    type: "agent",
    position: { x: x.x, y: x.y },
    data: {
      ...x,
      title: name(x),
      note:
        (
          {
            automation:
              "T" + (x.case || 1) + " · " + (x.language || "Playwright"),
            gate: (x.expiry || 60) + " min · Human review",
            trigger: "Manual or scheduled",
            end: "Save evidence",
            execute: "Edge · Local fixture",
            data: x.dataset?.product || "Transfers",
            condition: x.rule || "No failures",
          } as any
        )[x.role] || (x.policy === "local" ? "Local LLM" : "Project rules"),
      chosen: x.id === sel,
      input: side(x, false),
      output: side(x, true),
    },
  }));
  const risk = run?.steps.find((step: any) => step.role === "risk")?.output;
  const recommendation = risk?.evidence || risk;
  const currentNode = run?.graph.nodes.find((x: Step) => x.id === run.current);
  const p = run?.proposal;
  return (
    <div className="wf">
      <div className="bar">
        <select
          aria-label="Workflow library"
          value={id || "unsaved"}
          onChange={(e) => {
            const k = e.target.value;
            if (dirty && !confirm("Discard unsaved edits?")) return;
            const f = flows.find((v: any) => v.id === k);
            if (f) {
              open(f.draft, k);
              localStorage.setItem(url, k);
            } else {
              const g = template(k);
              if (state.model === "llama.cpp")
                g.nodes.forEach((x) => {
                  if (x.role === "risk") x.policy = "local";
                });
              open(g);
            }
          }}
        >
          {!id && <option value="unsaved">{graph.name}</option>}
          <optgroup label="Saved workflows">
            {flows.map((f: any) => (
              <option key={f.id} value={f.id}>
                {f.draft.name}
              </option>
            ))}
          </optgroup>
          <optgroup label="New from template">
            {Object.keys(templates).map((k) => (
              <option key={k}>{k}</option>
            ))}
          </optgroup>
        </select>
        <span>
          {dirty
            ? "Unsaved draft"
            : published
              ? "Published v" + version
              : "Saved draft"}
        </span>
        <button onClick={() => act("validate")} disabled={busy}>
          <Check />
          Validate
        </button>
        <button disabled={busy || !dirty} onClick={() => act("save")}>
          <Save />
          Save
        </button>
        <button disabled={busy || published} onClick={() => act("publish")}>
          Publish
        </button>
        <button
          className="primary"
          disabled={
            busy ||
            !published ||
            dirty ||
            runs.some((r: any) => active.includes(r.status))
          }
          onClick={() => act("run")}
        >
          <Play />
          Run
        </button>
      </div>
      <div className="tabs">
        {["Canvas", "List", "Runs", "Versions & schedule"].map((k) => (
          <button
            key={k}
            className={k === mode ? "here" : ""}
            onClick={() => {
              view(k);
              tell("");
              if (k === "Runs") {
                void list().catch((e) => tell(String(e)));
                if (!rid) watch(runs[0]?.id || "");
              }
            }}
          >
            {k}
            {k === "Runs" && runs.length ? " (" + runs.length + ")" : ""}
          </button>
        ))}
        <span>
          {message ||
            (!state.cases.length
              ? "Load requirements and design test cases before regression."
              : published
                ? "Runs use the published version."
                : "Validate, then publish to enable Run.")}
        </span>
      </div>
      {mode === "Versions & schedule" ? (
        <div className="panel">
          <h2>Published versions</h2>
          <p>
            Publishing pauses the schedule. A running server is required.
            Overlapping runs are skipped.
          </p>
          {version ? (
            <>
              <label>
                Interval in minutes
                <input
                  type="number"
                  min={5}
                  value={mins}
                  onChange={(e) => interval(+e.target.value)}
                />
              </label>
              <button
                disabled={busy || mins < 5}
                onClick={() => act("schedule", mins)}
              >
                Schedule v{version}
              </button>{" "}
              <button onClick={() => act("schedule")}>Pause</button>
              <p>
                {flow.interval_min
                  ? "Next run " +
                    new Date(flow.next_fire * 1000).toLocaleString()
                  : "Paused"}
              </p>
              {flow.versions.map((v: any, i: number) => (
                <article key={i}>
                  v{i + 1} · {v.graph.name} · {v.owner} ·{" "}
                  {new Date(v.at * 1000).toLocaleString()}
                  <button onClick={() => open(v.graph)}>
                    Copy to new draft
                  </button>
                </article>
              ))}
            </>
          ) : (
            <p>Publish a version first.</p>
          )}
        </div>
      ) : mode === "Runs" ? (
        <div className="runGrid">
          <div className="panel">
            <h2>Project runs</h2>
            {runs.map((r: any) => (
              <button
                key={r.id}
                className={rid === r.id ? "here" : ""}
                onClick={() => {
                  watch(r.id);
                  tell("");
                }}
              >
                {run?.id === r.id ? run.status : r.status} ·{" "}
                {new Date(r.started * 1000).toLocaleString()}
              </button>
            ))}
          </div>
          <div className="panel">
            {!run ? (
              <p>
                {rid
                  ? "Loading run…"
                  : "Publish and run a workflow to see evidence."}
              </p>
            ) : (
              <>
                <h2>
                  {run.graph.name} · v{run.version}
                </h2>
                <h3>{run.status}</h3>
                <p>
                  {run.actor} · {run.steps.length}/{run.order.length} steps{" "}
                  {active.includes(run.status) && currentNode
                    ? " · " + name(currentNode)
                    : ""}{" "}
                  {run.error || ""}
                </p>
                {recommendation && (
                  <div className="review">
                    <strong>
                      Release recommendation · {recommendation.recommendation}
                    </strong>
                    <p>
                      {recommendation.missing.length} uncovered requirements ·{" "}
                      {recommendation.failed.length} latest failures ·{" "}
                      {recommendation.runs} browser runs
                    </p>
                    {risk.advice && <p>Local model review · {risk.advice}</p>}
                  </div>
                )}
                {run.job && <Live key={run.job} pid={pid} job={run.job} />}
                {run.status === "Waiting for approval" && (
                  <div className="review">
                    <b>
                      Review by{" "}
                      {new Date(run.expires * 1000).toLocaleTimeString()}
                    </b>
                    {p && (
                      <>
                        <p>
                          R{p.req} / T{p.case} · {p.step} → {p.expected} ·{" "}
                          {p.language}
                        </p>
                        <pre>{p.source}</pre>
                        <small>SHA-256 {p.digest}</small>
                      </>
                    )}
                    <label>
                      Review comment
                      <input
                        value={comment}
                        onChange={(e) => write(e.target.value)}
                      />
                    </label>
                    <button
                      className="primary"
                      disabled={!comment.trim() || busy}
                      onClick={() => act("approve")}
                    >
                      Approve and continue
                    </button>{" "}
                    <button
                      disabled={!comment.trim() || busy}
                      onClick={() => act("reject")}
                    >
                      Reject
                    </button>
                  </div>
                )}
                {active.includes(run.status) && (
                  <button disabled={busy} onClick={() => act("cancel")}>
                    Cancel at checkpoint
                  </button>
                )}
                {run.order.map((key: string, i: number) => {
                  const step = run.steps[i],
                    a = run.graph.nodes.find((x: Step) => x.id === key);
                  return (
                    <details key={key}>
                      <summary>
                        {i + 1} · {name(a)} —{" "}
                        {step
                          ? "Recorded · " +
                            new Date(step.at * 1000).toLocaleTimeString()
                          : key === run.current
                            ? run.status
                            : "Pending"}
                      </summary>
                      {step && (
                        <pre>{JSON.stringify(step.output, null, 2)}</pre>
                      )}
                    </details>
                  );
                })}
                <button onClick={() => go(6)}>Execution reports</button>
              </>
            )}
          </div>
        </div>
      ) : (
        <div className="builder">
          <div className="palette">
            <h2>
              Agents <small>13</small>
            </h2>
            <input
              placeholder="Find an agent"
              value={query}
              onChange={(e) => search(e.target.value)}
            />
            {Object.keys(roles)
              .filter(
                (k) =>
                  !["trigger", "end"].includes(k) &&
                  roles[k][0].toLowerCase().includes(query.toLowerCase()),
              )
              .map((k) => (
                <React.Fragment key={k}>
                  {k === "gate" && <h2>Controls</h2>}
                  <button
                    title={roles[k][1] + " · Add before Finish"}
                    onClick={() => insert(k)}
                  >
                    <Icon role={k} />
                    {roles[k][0]}
                    <Plus size={13} />
                  </button>
                </React.Fragment>
              ))}
          </div>
          {mode === "Canvas" ? (
            <div className="diagram">
              <ReactFlow
                key={epoch}
                nodeTypes={types}
                fitView
                fitViewOptions={{ padding: 0.13, maxZoom: 1.1 }}
                minZoom={0.2}
                deleteKeyCode={null}
                nodes={visual}
                edges={edges.map(([source, target]) => ({
                  id: source + ">" + target,
                  source,
                  target,
                  type: "smoothstep",
                  style: { stroke: "#7392ba", strokeWidth: 2 },
                  markerEnd: { type: MarkerType.ArrowClosed, color: "#7392ba" },
                }))}
                onNodesChange={(changes) => {
                  const moved = applyNodeChanges(visual, changes);
                  if (
                    moved.some(
                      (v, i) =>
                        v.position.x !== nodes[i].x ||
                        v.position.y !== nodes[i].y,
                    )
                  )
                    edit({
                      nodes: nodes.map((x, i) => ({
                        ...x,
                        ...moved[i].position,
                      })),
                    });
                }}
                onNodeClick={(_, x) => select(x.id)}
                onConnect={(e) => connect(e.source, e.target)}
              >
                <Background gap={18} color="#c9d3e1" />
                <Controls />
                <MiniMap style={{ width: 100, height: 66 }} />
              </ReactFlow>
            </div>
          ) : (
            <div className="panel">
              {nodes.map((x, i) => (
                <button
                  className={x.id === sel ? "here" : ""}
                  key={x.id}
                  onClick={() => select(x.id)}
                >
                  {i + 1}. {name(x)}
                </button>
              ))}
            </div>
          )}
          <div className="inspector">
            <h2>Configuration</h2>
            {n && (
              <>
                <h3>
                  <Icon role={n.role} />
                  {roles[n.role][0]}
                </h3>
                <p>{roles[n.role][1]}</p>
                <label>
                  Step label
                  <input
                    value={n.label || ""}
                    placeholder={roles[n.role][0]}
                    onChange={(e) => patch({ label: e.target.value })}
                  />
                </label>
                {[
                  "requirements",
                  "design",
                  "edge",
                  "risk",
                  "coverage",
                  "quality",
                  "defect",
                ].includes(n.role) && (
                  <>
                    <label>
                      Reasoning
                      <select
                        value={n.policy || "auto"}
                        onChange={(e) => patch({ policy: e.target.value })}
                      >
                        <option value="auto">Default</option>
                        <option value="rules">Rules only</option>
                        <option value="local">Local LLM</option>
                      </select>
                    </label>
                    {n.policy === "local" && (
                      <label>
                        Review focus
                        <textarea
                          value={n.focus || ""}
                          onChange={(e) => patch({ focus: e.target.value })}
                        />
                      </label>
                    )}
                  </>
                )}
                {n.role === "automation" && (
                  <>
                    <label>
                      Transfer case
                      <select
                        value={n.case || 1}
                        onChange={(e) => patch({ case: +e.target.value })}
                      >
                        {state.cases.map((t: any) => (
                          <option
                            key={t.id}
                            disabled={t.amount === null}
                            value={t.id}
                          >
                            T{t.id} · {t.step}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label>
                      Framework
                      <select
                        value={n.language || "Playwright"}
                        onChange={(e) => patch({ language: e.target.value })}
                      >
                        <option>Playwright</option>
                        <option disabled={!state.selenium}>Selenium</option>
                      </select>
                    </label>
                  </>
                )}
                {["automation", "execute"].includes(n.role) && (
                  <label>
                    <input
                      type="checkbox"
                      disabled={!state.desktop}
                      checked={graph.headed}
                      onChange={(e) => edit({ headed: e.target.checked })}
                    />{" "}
                    Open Edge on desktop
                  </label>
                )}
                {n.role === "gate" && (
                  <label>
                    Expires after (minutes)
                    <input
                      type="number"
                      value={n.expiry ?? 60}
                      onChange={(e) => patch({ expiry: +e.target.value })}
                    />
                  </label>
                )}
                {n.role === "condition" && (
                  <>
                    <select
                      value={n.rule || "No failures"}
                      onChange={(e) => patch({ rule: e.target.value })}
                    >
                      <option>No failures</option>
                      <option>Coverage threshold</option>
                      <option>API passed</option>
                    </select>
                    {n.rule === "Coverage threshold" && (
                      <label>
                        Minimum %
                        <input
                          type="number"
                          value={n.threshold ?? 100}
                          onChange={(e) =>
                            patch({ threshold: +e.target.value })
                          }
                        />
                      </label>
                    )}
                  </>
                )}
                {n.role === "data" && (
                  <DatasetEditor
                    value={n.dataset || {}}
                    change={(dataset: any) => patch({ dataset })}
                  />
                )}
                {n.role === "api" && (
                  <button onClick={() => go(8)}>Open API studio</button>
                )}
                <h3>Connections</h3>
                {edges
                  .filter((e) => e.includes(n.id))
                  .map((e) => (
                    <button
                      key={e.join()}
                      title="Remove connection"
                      onClick={() =>
                        edit({ edges: edges.filter((v) => v !== e) })
                      }
                    >
                      {e[0] === n.id ? "To " : "From "}
                      {name(
                        nodes.find(
                          (x) => x.id === (e[0] === n.id ? e[1] : e[0]),
                        )!,
                      )}{" "}
                      ×
                    </button>
                  ))}
                {n.role !== "end" && (
                  <select
                    aria-label="Connect to"
                    value=""
                    onChange={(e) => connect(n.id, e.target.value)}
                  >
                    <option value="">Connect to…</option>
                    {nodes
                      .filter((x) => x !== n && x.role !== "trigger")
                      .map((x) => (
                        <option key={x.id} value={x.id}>
                          {name(x)}
                        </option>
                      ))}
                  </select>
                )}
                {!["trigger", "end"].includes(n.role) && (
                  <button
                    onClick={() => {
                      edit({
                        nodes: nodes.filter((x) => x !== n),
                        edges: edges.filter((e) => !e.includes(n.id)),
                      });
                      select(nodes[0].id);
                    }}
                  >
                    Remove step
                  </button>
                )}
              </>
            )}
            <h3>Workflow</h3>
            <label>
              Name
              <input
                value={graph.name}
                onChange={(e) => edit({ name: e.target.value })}
              />
            </label>
            <label>
              Release
              <input
                value={graph.release}
                onChange={(e) => edit({ release: e.target.value })}
              />
            </label>
            <button
              onClick={() => {
                edit({ nodes: arrange(nodes) });
                reset((x) => x + 1);
              }}
            >
              Arrange steps
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
