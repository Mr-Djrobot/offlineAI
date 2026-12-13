import React, { useState } from "react";
import {
  ArrowUp,
  ArrowUpRight,
  Check,
  ChevronRight,
  TriangleAlert,
  Fingerprint,
  Download,
  Play,
  RefreshCw,
  LockKeyhole,
  Workflow,
  SlidersHorizontal,
  Database,
  Braces,
  FileCheck2,
} from "lucide-react";

type Mission = {
  goal: string;
  at: number;
  steps: [string, string, number][];
  advice?: { answer: string; mode: string };
};
type Audit = {
  total: number;
  invalid: number[];
  recent: { id: number; at: number; action: string }[];
};
export type Extra = {
  snapshots?: string[];
  model?: string | null;
  semantic?: boolean;
  missions?: Mission[];
  dataset?: {
    rows: {
      account: string;
      customer: string;
      destination: string;
      amount: number | null;
      expected: string;
    }[];
    seed: number;
    accepted: number;
  };
  api?: {
    scenario: string;
    observed: string;
    ok: boolean;
    mapping: {
      request: { method: string; urlPath: string };
      response: { status: number };
    };
  }[];
  spec?: string;
  pilot?: {
    checks: [string, boolean][];
    median: number;
    maximum: number;
    at: number;
  };
};
type Props = {
  state: Extra;
  page: number;
  act: (
    action: string,
    target?: number,
    extra?: object,
    next?: number,
  ) => Promise<void>;
  navigate: (page: number) => void;
  save: (text: string, name: string) => void;
  audit?: Audit;
  refresh: () => void;
  busy: boolean;
  pending: number;
  req: number;
};
export type { Audit };

export function Mesh() {
  return (
    <svg
      className="mesh"
      viewBox="0 0 700 340"
      preserveAspectRatio="xMidYMid slice"
      aria-hidden="true"
    >
      <defs>
        <linearGradient id="filament" x1="0" x2="1">
          <stop stopColor="#5acdb2" stopOpacity="0" />
          <stop offset=".5" stopColor="#afff80" />
          <stop offset="1" stopColor="#44bac1" />
        </linearGradient>
      </defs>
      {Array.from({ length: 58 }, (_, i) => (
        <path
          key={i}
          d={
            "M -5 " +
            (295 - i * 2) +
            " C 240 " +
            (330 - i * 7) +
            " 280 " +
            (-130 + i * 9) +
            " 485 " +
            (90 + i * 3) +
            " S 650 " +
            (330 - i * 7) +
            " 780 " +
            (60 + i * 3)
          }
          stroke="url(#filament)"
          strokeWidth=".9"
          opacity={0.88 - i * 0.009}
          fill="none"
        />
      ))}
    </svg>
  );
}
export function Brand() {
  return (
    <div className="brand">
      <svg width="31" height="31" viewBox="0 0 32 32" fill="currentColor">
        <path d="M16 1 31 29H22L11.6 9.4ZM9.7 13 18 29H1Z" />
      </svg>
      AegisQA
    </div>
  );
}

export function Studio({
  state,
  page,
  act,
  navigate,
  save,
  audit,
  refresh,
  busy,
  pending,
  req,
}: Props) {
  const [goal, write] = useState(""),
    [count, setCount] = useState(25),
    [seed, setSeed] = useState(17);
  const [text, edit] = useState(""),
    [provider, select] = useState("Jira"),
    [spec, contract] = useState(state.spec || "");
  const { dataset, api, pilot } = state;
  const history = [...(state.missions || [])].reverse();
  const latest = history[0];
  const json = (o: unknown, name: string) =>
    save(JSON.stringify(o, null, 2), name + ".json");
  if (page === 0)
    return (
      <>
        <div className="hero">
          <Mesh />
          <div className="eyebrow">
            <span className="pulse" />
            {state.model
              ? state.model + " · LangGraph"
              : state.semantic
                ? "MiniLM · Local inference"
                : "Local workflow engine"}
          </div>
          <h1>What should we test?</h1>
          <form
            className="composer"
            onSubmit={(e) => {
              e.preventDefault();
              void act("mission", 0, {
                text: goal || "Prepare a full quality suite",
              });
              write("");
            }}
          >
            <Workflow size={20} />
            <input
              aria-label="Agent goal"
              value={goal}
              onChange={(e) => write(e.target.value)}
              maxLength={500}
              placeholder="Describe a quality goal, or prepare a full suite…"
            />
            <button aria-label="Run agent" title="Run agent">
              {busy ? <RefreshCw className="spin" /> : <ArrowUp />}
            </button>
          </form>
          <div className="suggest">
            {[
              "Prepare full suite",
              "Generate 50 records",
              "Simulate API errors",
              "Check readiness",
            ].map((s, i) => (
              <button key={s} onClick={() => act("mission", 0, { text: s })}>
                {[<Workflow />, <Database />, <Braces />, <FileCheck2 />][i]}
                {s}
              </button>
            ))}
          </div>
        </div>
        <div className="missiongrid">
          <section className="trail">
            <h2>
              Agent activity{" "}
              <em className={busy ? "" : "good"}>
                {busy ? "Working…" : latest ? "Plan complete" : "Ready"}
              </em>
            </h2>
            {!latest && (
              <p>
                Choose a goal above to start. The agent can draft cases, build
                data and check local API scenarios without running browser
                scripts.
              </p>
            )}
            {latest && (
              <>
                <h3>{latest.goal}</h3>
                <p>{new Date(latest.at * 1000).toLocaleString()}</p>
                {latest.steps.map(([title, detail, to], i) => (
                  <button
                    key={title}
                    className="step"
                    onClick={() => navigate(to)}
                  >
                    <i>
                      {i === latest.steps.length - 1 ? (
                        <ChevronRight />
                      ) : (
                        <Check />
                      )}
                    </i>
                    <div>
                      <strong>{title}</strong>
                      <span>{detail}</span>
                    </div>
                    <ArrowUpRight />
                  </button>
                ))}
                {latest.advice && (
                  <p>
                    {latest.advice.mode} · {latest.advice.answer}
                  </p>
                )}
              </>
            )}
            {history.slice(1).map((m, i) => (
              <details key={i}>
                <summary>{m.goal}</summary>
                {m.steps.map((s) => (
                  <p key={s[0]}>{s[1]}</p>
                ))}
              </details>
            ))}
          </section>
          <div>
            <section className="review">
              <div className="eyebrow">
                <LockKeyhole size={15} />
                Approval gate
              </div>
              <div className="huge">{pending}</div>
              <h3>
                {pending === 1 ? "Case awaits review" : "Cases awaiting review"}
              </h3>
              <p>Only approved cases can generate runnable scripts.</p>
              <button onClick={() => navigate(req ? 2 : 1)}>
                {req ? "Review cases" : "Add requirements"}
                <ArrowUpRight size={17} />
              </button>
              {!req && (
                <button
                  className="link"
                  onClick={() =>
                    act("import", 0, { source: "Transfer sandbox" }, 1)
                  }
                >
                  Load transfer example
                </button>
              )}
            </section>
            <section>
              <h2>Local tools</h2>
              {[
                ["Synthetic records", dataset?.rows.length, 7],
                ["API scenarios", api?.length, 8],
                ["Pilot checks", pilot?.checks.length, 11],
              ].map(([label, n, to]) => (
                <button
                  className="stat"
                  key={label}
                  onClick={() => navigate(Number(to))}
                >
                  {label}
                  <strong>{n ?? "—"}</strong>
                  <ChevronRight size={15} />
                </button>
              ))}
            </section>
          </div>
        </div>
      </>
    );
  if (page === 7)
    return (
      <section>
        <h2>
          Transfer dataset <SlidersHorizontal />
        </h2>
        <p>
          Synthetic INR transactions with invalid, missing and boundary amounts.
          The same seed reproduces the same rows.
        </p>
        <form
          className="actions"
          onSubmit={(e) => {
            e.preventDefault();
            void act("dataset", 0, { count, seed });
          }}
        >
          <label>
            Rows
            <input
              type="number"
              min={1}
              max={1000}
              required
              value={count}
              onChange={(e) => setCount(+e.target.value)}
            />
          </label>
          <label>
            Seed
            <input
              type="number"
              min={0}
              max={999999}
              required
              value={seed}
              onChange={(e) => setSeed(+e.target.value)}
            />
          </label>
          <button>Generate data</button>
        </form>
        {dataset && (
          <>
            <article>
              Seed {dataset.seed} · {dataset.accepted} accepted ·{" "}
              {dataset.rows.length - dataset.accepted} rejected
              <button
                className="light"
                onClick={() => json(dataset, "synthetic-transfers")}
              >
                <Download size={16} />
                JSON
              </button>
            </article>
            <div className="scroll">
              <table>
                <thead>
                  <tr>
                    <th>Account</th>
                    <th>Customer</th>
                    <th>Amount</th>
                    <th>Expected</th>
                  </tr>
                </thead>
                <tbody>
                  {dataset.rows.map((r) => (
                    <tr key={r.account}>
                      <td>{r.account}</td>
                      <td>{r.customer}</td>
                      <td>{r.amount ?? "Missing"}</td>
                      <td>{r.expected}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </section>
    );
  if (page === 8)
    return (
      <section>
        <h2>
          API simulator <Braces />
        </h2>
        <p>
          Paste OpenAPI JSON or leave blank to test the transfer fixture. Ten
          response scenarios per operation run in memory. No live requests.
        </p>
        <textarea
          aria-label="OpenAPI JSON"
          value={spec}
          onChange={(e) => contract(e.target.value)}
          placeholder='{"openapi":"3.0.0","paths":{"/transfers":{"post":{}}}}'
        />
        <div className="actions">
          <button onClick={() => act("simulate", 0, { text: spec })}>
            <Play size={16} />
            Run simulations
          </button>
          {api && (
            <button
              className="light"
              onClick={() =>
                json(
                  { mappings: api.map((a) => a.mapping) },
                  "wiremock-scenarios",
                )
              }
            >
              Export mappings
            </button>
          )}
        </div>
        {api?.map((r, i) => (
          <details key={i}>
            <summary>
              {r.ok ? "✓" : "×"} {r.mapping.request.method}{" "}
              {r.mapping.request.urlPath} · {r.scenario} · HTTP{" "}
              {r.mapping.response.status}
            </summary>
            <p>Observed {r.observed}</p>
            <pre>{JSON.stringify(r.mapping, null, 2)}</pre>
            <button onClick={() => json(r.mapping, "stub-" + i)}>
              Save individual stub
            </button>
          </details>
        ))}
      </section>
    );
  if (page === 9)
    return (
      <section>
        <h2>Import an offline export</h2>
        <p>
          Import issue exports, Confluence text or failed Jenkins JUnit checks.
          New records are linked to their source and sent to test design.
        </p>
        <select
          value={provider}
          onChange={(e) => {
            select(e.target.value);
            edit("");
          }}
        >
          {["Jira", "Xray", "Confluence", "GitLab", "Bitbucket", "Jenkins"].map(
            (p) => (
              <option key={p}>{p}</option>
            ),
          )}
        </select>
        <input
          key={provider}
          type="file"
          accept={
            provider === "Confluence"
              ? ".html,.txt"
              : provider === "Jenkins"
                ? ".xml"
                : ["Bitbucket", "GitLab"].includes(provider)
                  ? ".json"
                  : ".csv"
          }
          onChange={async (e) => {
            const f = e.target.files?.[0];
            if (f) edit(f.size <= 64000 ? await f.text() : "");
          }}
        />
        <textarea
          aria-label="Export contents"
          value={text}
          onChange={(e) => edit(e.target.value)}
          placeholder={
            provider === "Confluence"
              ? "<p>Transfer receipts need a reference.</p>"
              : provider === "Jenkins"
                ? "JUnit XML"
                : ["Bitbucket", "GitLab"].includes(provider)
                  ? "Issue list JSON"
                  : "Issue key,Summary\nBANK-42,Show a transfer receipt"
          }
        />
        <button
          disabled={!text.trim()}
          onClick={() => act("connect", 0, { source: provider, text }, 1)}
        >
          Import and design
        </button>
        {state.snapshots?.includes(provider) && (
          <button
            className="light"
            onClick={() => act("sync", 0, { source: provider }, 1)}
          >
            Sync assigned export
          </button>
        )}
      </section>
    );
  if (page === 10)
    return (
      <section>
        <h2>
          Account audit{" "}
          <button className="light" onClick={refresh}>
            <RefreshCw size={16} />
            Verify again
          </button>
        </h2>
        {audit && (
          <>
            <h3>
              <Fingerprint /> {audit.total - audit.invalid.length} of{" "}
              {audit.total} signatures verified
            </h3>
            <p>
              HMAC verification covers your account across projects. It cannot
              detect deleted rows. The latest 15 events appear below.
            </p>
            {audit.invalid.length > 0 && (
              <p role="alert">
                Invalid signatures on events {audit.invalid.join(", ")}
              </p>
            )}
            {audit.recent.map((e) => (
              <article key={e.id}>
                <code>{e.action}</code>
                <time>{new Date(e.at * 1000).toLocaleString()}</time>
              </article>
            ))}
          </>
        )}
      </section>
    );
  if (page === 11)
    return (
      <section>
        <h2>
          Pilot readiness{" "}
          <button onClick={() => act("pilot")}>Run checks</button>
        </h2>
        <p>
          Project evidence and a ten-iteration local benchmark. Deployment
          security and customer acceptance require separate review.
        </p>
        {pilot && (
          <>
            <h3>
              100 records · median {pilot.median} ms · max {pilot.maximum} ms
            </h3>
            <p>{new Date(pilot.at * 1000).toLocaleString()}</p>
            {pilot.checks.map(([k, v]) => (
              <article key={k}>
                {v ? <Check /> : <TriangleAlert />}
                <strong>{k}</strong>
                <em className={v ? "good" : ""}>
                  {v ? "Passed" : "Needs evidence"}
                </em>
              </article>
            ))}
            <button
              className="light"
              onClick={() => json(pilot, "pilot-evidence")}
            >
              Export evidence
            </button>
          </>
        )}
      </section>
    );
  return null;
}
