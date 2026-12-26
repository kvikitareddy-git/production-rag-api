import React, { useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  ArrowUpRight,
  ChevronRight,
  Database,
  FileText,
  PanelRight,
  Plus,
  RefreshCw,
  Trash2,
  Upload,
  X,
} from "lucide-react";
import { api } from "./api";

const browser=import.meta.env.MODE==="browser";
export const modes = {
  rerank: "Hybrid + rerank",
  hybrid: "Hybrid",
  vector: "Vector only",
};
const percent = (n) =>
  (n * 100).toLocaleString("en", { maximumFractionDigits: 1 }) + "%";
export const price = (amount) =>
  amount == null ? "Unpriced" : "$" + amount.toFixed(amount === 0 ? 2 : 6);

export function Modal({ title, onClose, children }) {
  const ref = useRef();
  useEffect(() => {
    const dialog = ref.current;
    dialog.showModal();
    return () => dialog.close();
  }, []);
  return (
    <dialog
      ref={ref}
      onCancel={(e) => {
        e.preventDefault();
        onClose?.();
      }}
      aria-labelledby="dialog-title"
      onClick={(e) => {
        if (e.target === ref.current) onClose?.();
      }}
    >
      <div className="inside">
        <div className="spread">
          <h2 id="dialog-title">{title}</h2>
          {onClose && (
            <button className="icon" aria-label="Close" onClick={onClose}>
              <X />
            </button>
          )}
        </div>
        {children}
      </div>
    </dialog>
  );
}

export function Evidence({ result, source, close }) {
  const { trace, hits } = result;
  return (
    <Modal title={source ? "Source passage" : "Answer details"} onClose={close}>
      {source && (
        <div className="source-name">
          <FileText />
          {source.filename} · Page {source.page}
        </div>
      )}
      {!source && (
        <>
          <div className="trace">
            <span>
              Retrieval<strong>{browser && trace.fallback ? "Text search" : modes[trace.mode]}</strong>
            </span>
            <span>
              Answer<strong>{trace.cached ? "Cached" : trace.strategy}</strong>
            </span>
            <span>
              Query time<strong>{trace.latency_ms} ms</strong>
            </span>
            <span>
              Model cost<strong>{price(trace.cost_usd)}</strong>
            </span>
            <span>
              Input
              <strong>
                {trace.usage.input} {trace.usage.unit}
              </strong>
            </span>
            <span>
              Output
              <strong>
                {trace.usage.output} {trace.usage.unit}
              </strong>
            </span>
          </div>
          <p className="micro">Trace {trace.id}</p>
          {trace.prompt ? (
            <details>
              <summary>Generation prompt</summary>
              <pre>{JSON.stringify(trace.prompt, null, 2)}</pre>
            </details>
          ) : (
            <p className="muted">
              Local answers use source sentences directly. No generation prompt
              was sent.
            </p>
          )}
          <h3>Retrieved passages ({hits.length})</h3>
        </>
      )}
      {hits
        .filter((h) => !source || source.id === h.id)
        .map((h) => {
          const cite = source || result.citations.find((c) => c.id === h.id);
          const pos = cite ? h.text.indexOf(cite.quote) : -1;
          return (
            <article className="passage" key={h.id}>
              {!source && (
                <b>
                  {h.filename} · Page {h.page}
                </b>
              )}
              <p>
                {pos < 0 ? (
                  h.text
                ) : (
                  <>
                    {h.text.slice(0, pos)}
                    <mark>{cite.quote}</mark>
                    {h.text.slice(pos + cite.quote.length)}
                  </>
                )}
              </p>
              <div className="micro">
                Cosine {h.cosine.toFixed(3)}{" "}
                {h.bm25 != null &&
                  " · BM25 " +
                    h.bm25.toFixed(3) +
                    " · RRF " +
                    h.rrf.toFixed(4)}{" "}
                {h.rerank != null && " · Rerank " + h.rerank.toFixed(2)}
              </div>
            </article>
          );
        })}
    </Modal>
  );
}

export function Documents({ docs, upload, samples, select, remove, busy }) {
  return (
    <section className="page">
      <header className="spread">
        <h1>Documents</h1>
        <button className="solid" onClick={upload} disabled={busy}>
          <Plus />
          Upload PDF
        </button>
      </header>
      <p className="sub">
        Select one PDF to start a focused chat, or search across your library.
      </p>
      <button className="drop" onClick={upload} disabled={busy}>
        <Upload />
        <strong>Drop PDFs here or browse files</strong>
        <small>Searchable text · Up to 10 MiB and 100 pages per file</small>
      </button>
      <div className="spread linehead">
        <h3>Library ({docs.length})</h3>
        <button className="link" disabled={busy} onClick={samples}>
          <Database />
          Add sample PDFs
        </button>
      </div>
      {docs.length ? (
        <div className="panel">
          {docs.map((doc) => (
            <div className="doc" key={doc.id}>
              <button
                className="doc-title"
                disabled={busy}
                onClick={() => select(doc.id)}
              >
                <span className="tile lavender">
                  <FileText />
                </span>
                <div>
                  <b>{doc.filename}</b>
                  <small>
                    {doc.pages} {doc.pages === 1 ? "page" : "pages"} ·{" "}
                    {doc.chunks} {doc.chunks === 1 ? "chunk" : "chunks"}
                  </small>
                </div>
                <ChevronRight />
              </button>
              <button
                className="icon danger"
                aria-label={"Remove " + doc.filename}
                onClick={() => remove(doc)}
                disabled={busy}
              >
                <Trash2 />
              </button>
            </div>
          ))}
        </div>
      ) : (
        <p className="muted">
          Upload a PDF or add the three fictional handbooks to try AskPDF.
        </p>
      )}
    </section>
  );
}

export function Dashboard({ view }) {
  const [data, setData] = useState(null),
    [error, setError] = useState(""),
    [n, refresh] = useState(0);
  useEffect(() => {
    let active = true;
    setError("");
    api(view === "analytics" ? "/metrics" : "/evaluation")
      .then((r) => {
        if (active) setData(r);
      })
      .catch((e) => {
        if (active) setError(e.message);
      });
    return () => {
      active = false;
    };
  }, [n, view]);
  return (
    <section className="page">
      <header className="spread">
        <h1>{view === "analytics" ? "Analytics" : "Evaluation"}</h1>
        <button className="quiet" onClick={() => refresh(n + 1)}>
          <RefreshCw /> Refresh
        </button>
      </header>
      {error ? (
        <p role="alert">{error}</p>
      ) : !data ? (
        <p>Loading…</p>
      ) : view === "analytics" ? (
        <Analytics data={data} />
      ) : (
        <Evaluation data={data} />
      )}
    </section>
  );
}

function Analytics({ data: d }) {
  const max = Math.max(1, ...d.latencies);
  const stats = [
    ["Queries", d.queries],
    ["p95 latency", d.queries ? Math.round(d.p95_ms) + " ms" : "—"],
    ["Answer cache", d.queries ? percent(d.cache_rate) : "—"],
    ["Cost per query", d.queries ? price(d.cost_per_query) : "—"],
    ["Rated helpful", d.ratings ? d.helpful + " / " + d.ratings : "—"],
    ["Abstentions", d.abstentions],
    ["Model fallbacks", d.fallbacks],
    browser ? ["Indexed PDFs",d.documents] : ["HTTP 5xx rate", percent(d.error_rate)],
  ];
  return (
    <>
      <p className="sub">
        {browser ? "Up to 500 queries from this tab. Refreshing clears the data." : "The latest 500 queries in this workspace. HTTP counters cover the full database history."}
      </p>
      {d.alerts.map((msg) => (
        <div className="warning" key={msg}>
          <AlertTriangle />
          {msg}
        </div>
      ))}
      <div className="stats">
        {stats.map(([label, value]) => (
          <div className="panel" key={label}>
            {label}
            <strong>{value}</strong>
          </div>
        ))}
      </div>
      <div className="panel chart">
        <h3>Recent query latency</h3>
        {d.latencies.length ? (
          <>
            <div className="bars" aria-label="Query duration in milliseconds">
              {d.latencies.map((t, i) => (
                <i
                  key={i}
                  style={{ height: Math.max(1, (100 * t) / max) + "%" }}
                  title={t + " ms"}
                />
              ))}
            </div>
            <div className="spread micro">
              <span>Latest {d.latencies.length} queries</span>
              <span>Peak {max.toFixed(1)} ms</span>
            </div>
          </>
        ) : (
          <p className="muted">Ask a question to see its response time here.</p>
        )}
      </div>
      <p className="muted">
        Costs include configured model API fees only. Local inference has no API
        fee. This workspace uses {d.generator || "local extraction"}.
      </p>
    </>
  );
}

function Evaluation({ data }) {
  const [size, select] = useState(data.default_size);
  const runs = data.runs.filter((r) => r.size === size);
  const peak = Math.max(...runs.map((r) => r.p95_ms));
  return (
    <>
      <p className="sub">
        {browser?"Saved FastAPI benchmark":"Saved benchmark"} on three fictional PDFs with {data.answerable}{" "}
        answerable questions and {data.unanswerable} unsupported questions. Your
        uploads are excluded.
      </p>
      <div className="spread linehead">
        <h3>Chunk size</h3>
        <div className="segmented">
          {[...new Set(data.runs.map((r) => r.size))].map((s) => (
            <button key={s} onClick={() => select(s)} aria-pressed={size === s}>
              {s} tokens
            </button>
          ))}
        </div>
      </div>
      <div className="panel table-wrap">
        <table>
          <thead>
            <tr>
              <th>Search</th>
              <th>Recall@5</th>
              <th>MRR@5</th>
              <th>Answers</th>
              <th>Refusals</th>
              <th>p95</th>
            </tr>
          </thead>
          <tbody>
            {runs.map((r) => (
              <tr key={r.mode}>
                <th>{modes[r.mode]}</th>
                <td>{percent(r.recall5)}</td>
                <td>{r.mrr5.toFixed(3)}</td>
                <td>{percent(r.answer_accuracy)}</td>
                <td>{percent(r.refusal_accuracy)}</td>
                <td>{r.p95_ms} ms</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="panel chart">
        <h3>Answer accuracy and retrieval time</h3>
        <div className="legend">
          <span>Correct answer and page</span>
          <span>p95 relative to slowest mode</span>
        </div>
        {runs.map((r) => (
          <div className="comparison" key={r.mode}>
            <b>{modes[r.mode]}</b>
            <div>
              <i style={{ width: r.answer_accuracy * 100 + "%" }} />
              <i style={{ width: (r.p95_ms / peak) * 100 + "%" }} />
            </div>
            <div>
              {percent(r.answer_accuracy)}
              <br />
              {r.p95_ms} ms
            </div>
          </div>
        ))}
      </div>
      <p className="muted">
        Recall measures how often the expected passage appears in the first five
        hits. MRR gives more credit for earlier hits. The reranked mode also
        scores individual sentences. Timings depend on the machine.
      </p>
      {runs
        .filter((r) => r.misses.length)
        .map((r) => (
          <details key={r.mode}>
            <summary>
              {modes[r.mode]} · {r.misses.length} missed cases
            </summary>
            {r.misses.map((m) => (
              <div key={m.question} className="passage">
                <b>{m.question}</b>
                <p>Expected {m.expected}</p>
                <p>Returned “{m.actual}”</p>
              </div>
            ))}
          </details>
        ))}
    </>
  );
}

export function Help({ close }) {
  return (
    <Modal title="How AskPDF works" onClose={close}>
      <p>
        Upload a searchable PDF or try one of the sample questions. Samples add
        three fictional PDFs to your library. Use the document menu to narrow
        your search.
      </p>
      <h3>Choose a search mode</h3>
      <p>
        <b>Vector only</b> finds similar meanings. <b>Hybrid</b> adds keyword
        matches for codes and names. <b>Hybrid + rerank</b> checks the best
        passages and scores individual sentences.
      </p>
      <h3>Check the source</h3>
      <p>
        Click the citation to see the original passage. <PanelRight size={14} />{" "}
        Answer details shows the retrieved text and query cost. Each question
        stands alone. Chats stay in this tab until you reload.
      </p>
      <p>
        {browser?"PDFs, questions and feedback stay in memory in this tab. Refresh to clear them. The first use downloads up to 60 MB of models and search software. If your device can’t load them, AskPDF switches to text search.":"Indexed text persists on the server until you remove the PDF. Everyone with workspace access shares the library. Use non-sensitive documents for demos."}
      </p>
      <a href={browser?"https://github.com/kvikitareddy-git/production-rag-api#api-examples":"/docs"} target="_blank" rel="noreferrer" className="link">
        API documentation <ArrowUpRight />
      </a>
    </Modal>
  );
}
