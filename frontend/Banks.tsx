import React, { useState } from "react";
const defaults: any = {
  product: "Transfers",
  currency: "INR",
  seed: 17,
  count: 25,
  lower: 1,
  upper: 10000,
  invalid: 20,
  mode: "Mixed",
  fields: {},
};
const options: any = {
  product: ["Transfers", "Cards", "KYC", "Loans", "Insurance", "FX"],
  currency: ["INR", "USD", "EUR", "GBP"],
  mode: ["Mixed", "Boundary", "Valid", "Exceptions"],
};
const labels: any = {
  lower: "Minimum",
  upper: "Maximum",
  count: "Rows (1–1000)",
  invalid: "Exception probability %",
  seed: "Random seed",
};
export function DatasetEditor({ value, change }: any) {
  const cfg = { ...defaults, ...value };
  return (
    <div className="datasetFields">
      {Object.keys(defaults)
        .filter(
          (k) => k !== "fields" && (k !== "invalid" || cfg.mode === "Mixed"),
        )
        .map((k) => (
          <label key={k}>
            {labels[k] || k[0].toUpperCase() + k.slice(1)}
            {options[k] ? (
              <select
                value={cfg[k]}
                onChange={(e) => change({ ...cfg, [k]: e.target.value })}
              >
                {options[k].map((v: string) => (
                  <option key={v}>{v}</option>
                ))}
              </select>
            ) : (
              <input
                type="number"
                value={cfg[k]}
                onChange={(e) => change({ ...cfg, [k]: +e.target.value })}
              />
            )}
          </label>
        ))}
    </div>
  );
}
function download(name: string, content: string) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([content]));
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
const json = (v: any) => JSON.stringify(v, null, 2);
function exportsFor(d: any) {
  const keys = Object.keys(d.rows[0]);
  const cell = (v: any) =>
    '"' +
    String(v ?? "")
      .replace(/^([\s]*[=+@-])/, "'$1")
      .replaceAll('"', '""') +
    '"';
  return (
    <>
      <button onClick={() => download("synthetic.json", json(d))}>JSON</button>{" "}
      <button
        onClick={() =>
          download(
            "synthetic.csv",
            [keys, ...d.rows.map((r: any) => keys.map((k) => r[k]))]
              .map((row) => row.map(cell).join(","))
              .join("\r\n"),
          )
        }
      >
        CSV
      </button>
    </>
  );
}
export function Banks({ page, state, act, pid }: any) {
  const d = state.dataset,
    s = state.stub;
  const [cfg, set] = useState(d?.config || defaults),
    [fields, extra] = useState(json(cfg.fields)),
    [msg, tell] = useState(""),
    [limit, more] = useState(20);
  const [stub, update] = useState(
    s?.config || {
      method: "POST",
      path: "/transfers",
      scenario: "Custom",
      status: 200,
      delay: 0,
      match: {},
      response: { status: "ACCEPTED", reference: "TEST-001" },
      required: [],
    },
  );
  const [match, when] = useState(json(stub.match)),
    [response, reply] = useState(json(stub.response)),
    [body, send] = useState(json(stub.match)),
    [required, need] = useState(stub.required.join(", "));
  const url = s ? "/api/v1/projects/" + pid + "/mock" + s.config.path : "";
  async function attempt(fn: () => any) {
    tell("");
    try {
      await fn();
    } catch (e) {
      tell(String(e));
    }
  }
  const pick = (key: string, opts: string[]) => (
    <select
      value={stub[key]}
      onChange={(e) => update({ ...stub, [key]: e.target.value })}
    >
      {opts.map((v) => (
        <option key={v}>{v}</option>
      ))}
    </select>
  );
  if (page === 7)
    return (
      <section className="bank">
        <h2>Synthetic records</h2>
        <p>
          Use the same seed and settings to reproduce a batch. Boundary mode
          includes missing and out-of-range amounts.
        </p>
        <DatasetEditor value={cfg} change={set} />
        <label>
          Extra fields · JSON lists of synthetic choices
          <textarea value={fields} onChange={(e) => extra(e.target.value)} />
        </label>
        <p>Example · {json({ region: ["North", "West"] })}</p>
        <button
          onClick={() =>
            attempt(() =>
              act("dataset", 0, {
                banking: { ...cfg, fields: JSON.parse(fields) },
              }),
            )
          }
        >
          Generate batch
        </button>
        {msg && <p role="alert">{msg}</p>}
        {d?.rows?.length > 0 && (
          <>
            <h3>
              {d.config?.product || "Transfers"} · Seed {d.seed} ·{" "}
              {d.rows.length} rows{" "}
              {d.accepted !== undefined &&
                " · " +
                  d.accepted +
                  " accepted · " +
                  (d.rows.length - d.accepted) +
                  " rejected"}
            </h3>
            {d.approved ? (
              <>
                Approved v{d.version} · {d.approved} {exportsFor(d)}
              </>
            ) : (
              <button onClick={() => act("approve-data")}>
                Approve batch for export
              </button>
            )}
            <div className="records">
              <table>
                <thead>
                  <tr>
                    {Object.keys(d.rows[0]).map((k) => (
                      <th key={k}>{k}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {d.rows.slice(0, limit).map((r: any, i: number) => (
                    <tr key={i}>
                      {Object.keys(d.rows[0]).map((k) => (
                        <td key={k}>{String(r[k] ?? "Missing")}</td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {limit < d.rows.length && (
              <button onClick={() => more(limit + 50)}>Show more</button>
            )}
          </>
        )}
        {state.datasets?.map((v: any) => (
          <article key={v.version}>
            v{v.version} · {v.config?.product || "Transfers"} · {v.rows.length}{" "}
            rows · {v.approved} {exportsFor(v)}
          </article>
        ))}
      </section>
    );
  return (
    <section className="bank">
      <h2>Local HTTP mock</h2>
      <p>
        One active mapping per project. Saving a replacement stops the previous
        mapping. This endpoint uses your project session.
      </p>
      <div className="datasetFields">
        <label>
          Method{pick("method", ["GET", "POST", "PUT", "PATCH", "DELETE"])}
        </label>
        <label>
          Path
          <input
            value={stub.path}
            onChange={(e) => update({ ...stub, path: e.target.value })}
          />
        </label>
        <label>
          Scenario
          {pick("scenario", [
            "Custom",
            "Insufficient funds",
            "Invalid OTP",
            "Limit exceeded",
            "Duplicate payment",
            "KYC pending",
            "Fraud hold",
            "Policy expired",
            "Rate limited",
            "Service outage",
            "Timeout",
            "Malformed JSON",
          ])}
        </label>
        <label>
          Custom status
          <input
            type="number"
            value={stub.status}
            onChange={(e) => update({ ...stub, status: +e.target.value })}
          />
        </label>
        <label>
          Delay (ms)
          <input
            type="number"
            value={stub.delay}
            onChange={(e) => update({ ...stub, delay: +e.target.value })}
          />
        </label>
        <label>
          Required response keys
          <input value={required} onChange={(e) => need(e.target.value)} />
        </label>
      </div>
      <div className="datasetFields">
        <label>
          Match request fields · JSON
          <textarea value={match} onChange={(e) => when(e.target.value)} />
        </label>
        <label>
          Custom response · JSON
          <textarea value={response} onChange={(e) => reply(e.target.value)} />
        </label>
      </div>
      <button
        onClick={() =>
          attempt(() =>
            act("stub", 0, {
              stub: {
                ...stub,
                match: stub.method === "GET" ? {} : JSON.parse(match),
                response: JSON.parse(response),
                required: required
                  .split(",")
                  .map((v: string) => v.trim())
                  .filter(Boolean),
              },
            }),
          )
        }
      >
        Save mapping
      </button>
      {s && (
        <>
          <h3>
            v{s.version} · {s.active ? "Active" : "Stopped"} · {s.config.method}{" "}
            {url}
          </h3>
          {s.missing.length > 0 && (
            <p>Contract gaps · {s.missing.join(", ")}</p>
          )}
          <details>
            <summary>Compiled mapping</summary>
            <pre>{json(s.mapping)}</pre>
          </details>
          <button onClick={() => act(s.active ? "stop-mock" : "start-mock")}>
            {s.active ? "Stop mock" : "Start mock"}
          </button>{" "}
          <button onClick={() => download("mapping.json", json(s.mapping))}>
            Export WireMock JSON
          </button>
          {s.active && (
            <>
              <label>
                Test request · JSON
                <textarea value={body} onChange={(e) => send(e.target.value)} />
              </label>
              <button
                onClick={() =>
                  attempt(async () => {
                    const method = s.config.method,
                      start = performance.now();
                    const r = await fetch(url, {
                      method,
                      headers: {
                        "X-Aegis": "portal",
                        "Content-Type": "application/json",
                      },
                      body:
                        method === "GET"
                          ? undefined
                          : JSON.stringify(JSON.parse(body)),
                    });
                    tell(
                      "HTTP " +
                        r.status +
                        " · " +
                        Math.round(performance.now() - start) +
                        " ms\n" +
                        (await r.text()),
                    );
                  })
                }
              >
                Send request
              </button>
            </>
          )}
        </>
      )}
      {msg && <pre>{msg}</pre>}
    </section>
  );
}
