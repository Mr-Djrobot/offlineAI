import React, { useEffect, useState } from "react";
export function Connections({ pid, models = false, refresh }: any) {
  const [data, set] = useState<any>({ devices: [], models: [] }),
    [error, tell] = useState(""),
    [busy, wait] = useState(false);
  const [cfg, edit] = useState<any>({
    name: "Android test device",
    endpoint: "http://127.0.0.1:4723",
    platform: "Android",
    udid: "",
    app: "",
    activity: "",
    locator: "",
    expected: "",
  });
  async function load(body?: any) {
    wait(true);
    try {
      const r = await fetch(
        "/api/v1/projects/" + pid + "/connections",
        body
          ? {
              method: "POST",
              headers: {
                "Content-Type": "application/json",
                "X-Aegis": "portal",
              },
              body: JSON.stringify(body),
            }
          : {},
      );
      const d = await r.json();
      if (!r.ok)
        throw Error(
          typeof d.detail === "string" ? d.detail : JSON.stringify(d.detail),
        );
      set(d);
      tell(body ? "Appium connection verified and device saved." : "");
      if (body) refresh();
    } catch (e) {
      tell(String(e));
    } finally {
      wait(false);
    }
  }
  async function selectModel(key: string) {
    try {
      const m = data.models[+key];
      const r = await fetch("/api/v1/projects/" + pid + "/connections", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Aegis": "portal" },
        body: JSON.stringify({ model: { name: m.name, provider: m.source } }),
      });
      const d = await r.json();
      if (!r.ok) throw Error(d.detail);
      await load();
      tell("Selected " + m.name + " for this project");
      refresh();
    } catch (e) {
      tell(String(e));
    }
  }
  useEffect(() => {
    void load();
  }, [pid]);
  return (
    <section>
      <h2>{models ? "Offline model inventory" : "Connect an Appium device"}</h2>
      <p role="status">{error}</p>
      {models ? (
        <>
          <p>
            Models discovered on this machine. File presence does not mean a
            model is loaded.
          </p>
          <button onClick={() => load()}>Refresh models</button>
          <select
            aria-label="Offline model"
            value=""
            onChange={(e) => void selectModel(e.target.value)}
          >
            <option value="">Select installed model for this project</option>
            {data.models.map((m: any, i: number) => (
              <option key={i} value={i} disabled={!m.available}>{m.name} · {m.source}</option>
            ))}
          </select>
          <p>Selected model · {data.selected?.name||"Server default"}</p>
          {data.models.map((m: any, i: number) => (
            <article key={i}>
              {m.name} · {m.source} · {m.available ? "Serving" : "Not loaded"}{" "}
              {m.size ? Math.round(m.size / 1024 / 1024) + " MB" : ""}
            </article>
          ))}
          {!data.models.length && (
            <p>No local model files or running llama.cpp service found.</p>
          )}
        </>
      ) : (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void load({ device: cfg });
          }}
        >
          <label>
            Platform
            <select
              value={cfg.platform}
              onChange={(e) => edit({ ...cfg, platform: e.target.value })}
            >
              <option>Android</option>
              <option>iOS</option>
            </select>
          </label>
          {Object.keys(cfg)
            .filter((k) => k !== "platform")
            .map((k) => (
              <label key={k}>
                {k}
                <input
                  required={k !== "activity"}
                  value={cfg[k]}
                  onChange={(e) => edit({ ...cfg, [k]: e.target.value })}
                />
              </label>
            ))}
          <button disabled={busy}>Verify and save connection</button>
          <p>
            Start Appium first. Android uses UiAutomator2. iOS requires an
            Appium host with XCUITest. After saving, reserve the device below.
          </p>
        </form>
      )}
    </section>
  );
}
