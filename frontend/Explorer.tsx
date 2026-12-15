import React, { useEffect, useState } from "react";
export function Explorer({ project }: any) {
  const [items, set] = useState<any[]>([]),
    [revision, rev] = useState(0),
    [error, tell] = useState(""),
    [filter, find] = useState("");
  const blank = {
    id: "",
    directory: "Banking",
    suite: "Regression",
    version: "1",
    kind: "Test cases",
    name: "",
    content: "",
  };
  const [draft, edit] = useState<any>(blank);
  const endpoint = "/api/v1/projects/" + project.id + "/assets";
  async function load(body?: any) {
    try {
      const r = await fetch(
        endpoint,
        body
          ? {
              method: "POST",
              headers: {
                "Content-Type": "application/json",
                "X-Aegis": "portal",
              },
              body: JSON.stringify({ ...body, revision }),
            }
          : {},
      );
      const d = await r.json();
      if (!r.ok)
        throw Error(
          typeof d.detail === "string" ? d.detail : JSON.stringify(d.detail),
        );
      set(d.items);
      rev(d.revision);
      tell(body ? "Saved as draft. Previous edits are retained." : "");
    } catch (e) {
      tell(String(e));
    }
  }
  useEffect(() => {
    void load();
  }, [project.id]);
  const groups = [...new Set(items.map((v) => v.directory))];
  return (
    <section>
      <h2>Test explorer</h2>
      <p>Directory → {project.name} → Suite → Version → Assets</p>
      <p>
        Managed draft assets. Code and locator edits are stored for review and
        do not replace the approved execution template.
      </p>
      <input
        placeholder="Search assets"
        value={filter}
        onChange={(e) => find(e.target.value)}
      />
      <button onClick={() => edit(blank)}>New asset</button>
      <button onClick={() => load()}>Refresh</button>
      <p role="status">{error}</p>
      <div
        style={{
          display: "grid",
          gridTemplateColumns: "minmax(180px,1fr) 2fr",
          gap: 24,
        }}
      >
        <div>
          {groups.map((dir) => (
            <details open key={dir}>
              <summary>
                {dir} / {project.name}
              </summary>
              {[
                ...new Set(
                  items.filter((v) => v.directory === dir).map((v) => v.suite),
                ),
              ].map((suite) => (
                <details open key={suite}>
                  <summary>{suite}</summary>
                  {[
                    ...new Set(
                      items
                        .filter((v) => v.directory === dir && v.suite === suite)
                        .map((v) => v.version),
                    ),
                  ].map((version) => (
                    <details open key={version}>
                      <summary>Version {version}</summary>
                      {items
                        .filter(
                          (v) =>
                            v.directory === dir &&
                            v.suite === suite &&
                            v.version === version &&
                            v.name.toLowerCase().includes(filter.toLowerCase()),
                        )
                        .map((v) => (
                          <p key={v.id}>
                            <button onClick={() => edit(v)}>
                              {v.kind} / {v.name}
                            </button>
                          </p>
                        ))}
                    </details>
                  ))}
                </details>
              ))}
            </details>
          ))}
          {!items.length && (
            <p>Create a suite asset to start organizing your library.</p>
          )}
        </div>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void load(draft);
          }}
        >
          {["directory", "suite", "version", "name"].map((k) => (
            <label key={k}>
              {k}
              <input
                required
                value={draft[k]}
                onChange={(e) => edit({ ...draft, [k]: e.target.value })}
              />
            </label>
          ))}
          <label>
            Asset type
            <select
              value={draft.kind}
              onChange={(e) => edit({ ...draft, kind: e.target.value })}
            >
              {[
                "Test cases",
                "Elements",
                "RAG docs",
                "API mocking",
                "Test data",
                "Code",
              ].map((v) => (
                <option key={v}>{v}</option>
              ))}
            </select>
          </label>
          <label>
            Content
            <textarea
              rows={12}
              value={draft.content}
              onChange={(e) => edit({ ...draft, content: e.target.value })}
            />
          </label>
          <button>Save draft</button>
          {draft.history?.map((v: any, i: number) => (
            <details key={i}>
              <summary>
                Revision {i + 1} · {v.actor}
              </summary>
              <pre>{v.content}</pre>
            </details>
          ))}
        </form>
      </div>
    </section>
  );
}
export function Analytics({ state, pid }: any) {
  const [runs, set] = useState<any[]>([]),
    [detail, show] = useState<any>();
  useEffect(() => {
    fetch("/api/v1/projects/" + pid + "/pipelines/list")
      .then((r) => r.json())
      .then((d) => set(d.runs || []));
  }, [pid]);
  const days = [
    ...new Set<string>(
      state.runs.map((r: any) => new Date(r.at * 1000).toLocaleDateString()),
    ),
  ];
  return (
    <section>
      <h2>Execution trends</h2>
      {!days.length && (
        <p>
          Run tests to populate trends. No synthetic reporting data is added.
        </p>
      )}
      {days.map((day) => {
        const rows = state.runs.filter(
            (r: any) => new Date(r.at * 1000).toLocaleDateString() === day,
          ),
          pass = rows.filter((r: any) => r.status === "Passed").length;
        return (
          <p key={day}>
            {day} <meter min={0} max={rows.length} value={pass} /> {pass}/
            {rows.length} passed · {Math.round((pass / rows.length) * 100)}%
          </p>
        );
      })}
      <h2>Workflow waterfall</h2>
      <select
        aria-label="Workflow run"
        defaultValue=""
        onChange={(e) =>
          fetch(
            "/api/v1/projects/" +
              pid +
              "/pipelines/detail?id=" +
              e.target.value,
          )
            .then((r) => r.json())
            .then(show)
        }
      >
        <option value="" disabled>
          Select a run
        </option>
        {runs.map((r) => (
          <option key={r.id} value={r.id}>
            {new Date(r.started * 1000).toLocaleString()} · {r.status}
          </option>
        ))}
      </select>
      {detail?.steps.map((s: any, i: number) => {
        const duration = s.seconds || 0,
          start = Math.max(0, s.at - duration - detail.started),
          total = Math.max(
            1,
            ...detail.steps.map((v: any) => v.at - detail.started),
          );
        return (
          <div key={i} style={{ margin: "12px 0" }}>
            <small>
              {s.role} · {duration}s · +{start}s
            </small>
            <div style={{ background: "#edf2f8", height: 18 }}>
              <div
                title={JSON.stringify(s.output)}
                style={{
                  marginLeft: (start / total) * 100 + "%",
                  width: Math.max(0.5, (duration / total) * 100) + "%",
                  height: 18,
                  background: "#2457a6",
                }}
              />
            </div>
          </div>
        );
      })}
      <p>
        Durations use recorded workflow timestamps. Approval waiting appears as
        a gap.
      </p>
    </section>
  );
}
