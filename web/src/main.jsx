import React, { useState, useRef, useEffect } from "react";
import { createRoot } from "react-dom/client";
import {
  ArrowUp,
  ArrowUpRight,
  BookOpen,
  ChartNoAxesColumn,
  Check,
  ChevronDown,
  CircleHelp,
  Clipboard,
  Cpu,
  Files,
  FlaskConical,
  FolderOpen,
  Layers,
  Library,
  LoaderCircle,
  MessageCircle,
  PanelLeft,
  PanelRight,
  Paperclip,
  Plane,
  Plus,
  ScanText,
  SquarePen,
  ThumbsDown,
  ThumbsUp,
  Trash2,
  X,
  LockKeyhole,
  Armchair,
} from "lucide-react";
import "@fontsource-variable/dm-sans";
import "@fontsource-variable/source-serif-4";
import "@fontsource-variable/source-serif-4/wght-italic.css";
import { api, ask, setKey } from "./api";
import { Book } from "./Book";
import { Dashboard, Documents, Evidence, Help, Modal, modes } from "./Panels";
import "./style.css";

const browser = import.meta.env.MODE === "browser";
const examples = [
  {
    icon: Plane,
    theme: "lavender",
    question: "When are travel receipts due?",
    file: "Travel Handbook.pdf",
  },
  {
    icon: Cpu,
    theme: "teal",
    question: "What is the warranty for AX-401?",
    file: "Device Catalog.pdf",
  },
  {
    icon: Armchair,
    theme: "amber",
    question: "How many people fit in the Indigo room?",
    file: "Studio Guide.pdf",
  },
];
const navigation = [
  ["documents", Files, "Documents"],
  ["analytics", ChartNoAxesColumn, "Analytics"],
  ["evaluation", FlaskConical, "Evaluation"],
];
function Sidebar({
  view,
  go,
  docs,
  history,
  current,
  open,
  newChat,
  help,
  hide,
  busy,
}) {
  return (
    <aside>
      <div className="brand">
        <img src={import.meta.env.BASE_URL + "folio.svg"} alt="" width="34" />
        AskPDF
        <button
          className="icon mobile"
          onClick={hide}
          aria-label="Close sidebar"
        >
          <X />
        </button>
      </div>
      <button
        className="solid new-chat"
        disabled={busy}
        onClick={() => newChat()}
      >
        <Plus />
        New chat<kbd>{navigator.platform.includes("Mac") ? "⌘" : "Ctrl"} K</kbd>
      </button>
      <nav>
        {navigation.map(([id, Icon, title]) => (
          <button
            key={id}
            className={"nav " + (view === id ? "active" : "")}
            disabled={busy}
            onClick={() => go(id)}
          >
            <Icon />
            {title}
            {id === "documents" && <small>{docs.length}</small>}
          </button>
        ))}
      </nav>
      <div className="recent">
        <h4>Recent chats</h4>
        {!history.length ? (
          <div className="empty-history">Your chats will appear here.</div>
        ) : (
          history.map((c) => (
            <button
              className={
                "nav " + (c.id === current && view === "chat" ? "active" : "")
              }
              title={c.turns[0].question}
              key={c.id}
              disabled={busy}
              onClick={() => open(c)}
            >
              <MessageCircle />
              <span>{c.turns[0].question}</span>
            </button>
          ))
        )}
      </div>
      <div className="foot">
        <button className="nav" onClick={help}>
          <CircleHelp />
          How it works
        </button>
        <a href={browser ? "https://github.com/kvikitareddy-git/production-rag-api" : "/docs"} className="nav" target="_blank" rel="noreferrer">
          <BookOpen />
          {browser ? "View on GitHub" : "API docs"}
          <ArrowUpRight />
        </a>
      </div>
    </aside>
  );
}

function Composer({
  value,
  setValue,
  mode,
  setMode,
  submit,
  upload,
  busy,
  field,
  hasFiles,
}) {
  return (
    <form
      className="composer"
      onSubmit={(e) => {
        e.preventDefault();
        submit();
      }}
    >
      <textarea
        ref={field}
        aria-label="Ask a question"
        placeholder="Ask a question about your documents…"
        rows={2}
        maxLength={600}
        value={value}
        onChange={(e) => setValue(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
            e.preventDefault();
            submit();
          }
        }}
      />
      <div className="toolbar">
        <button
          type="button"
          className="attach"
          onClick={upload}
          disabled={busy}
          aria-label="Upload PDF"
        >
          <Paperclip />
          <span>Upload PDF</span>
        </button>
        <span className="sep" />
        <label className="selector">
          <Layers />
          {modes[mode]}
          <ChevronDown />
          <select
            value={mode}
            onChange={(e) => setMode(e.target.value)}
            disabled={busy}
            aria-label="Search mode"
          >
            {Object.entries(modes).map(([id, title]) => (
              <option key={id} value={id}>
                {title}
              </option>
            ))}
          </select>
        </label>
        <button
          type="submit"
          className="send"
          disabled={busy || !value.trim()}
          title={hasFiles ? "Send question" : "Choose your documents"}
          aria-label="Send question"
        >
          {busy ? <LoaderCircle className="spin" /> : <ArrowUp />}
        </button>
      </div>
    </form>
  );
}

function Turn({ turn, show, vote, notify }) {
  const { question, result } = turn;
  async function copy() {
    try {
      await navigator.clipboard.writeText(
        result.answer +
          "\n" +
          result.citations.map((c) => c.filename + ", p. " + c.page).join("\n"),
      );
      notify("Answer copied.");
    } catch {
      notify("Could not access the clipboard. Select the answer to copy it.");
    }
  }
  return (
    <div className="turn">
      <div className="question">{question}</div>
      <div className="reply">
        <img src={import.meta.env.BASE_URL + "folio.svg"} alt="AskPDF" />
        {!result ? (
          <p className={turn.partial ? "" : "pending"}>
            {turn.partial || turn.progress || "Searching documents…"}
          </p>
        ) : (
          <div className="answer">
            <p>{result.answer}</p>
            {result.abstained ? (
              <small>
                Try a more specific question or select a different PDF.
              </small>
            ) : (
              <div className="sources">
                {result.citations.map((source, i) => (
                  <button
                    key={i}
                    className="source"
                    onClick={() => show({ source, result })}
                  >
                    <ScanText />
                    <span>
                      {source.filename} · p. {source.page}
                    </span>
                    <ArrowUpRight />
                  </button>
                ))}
              </div>
            )}
            {result.trace.fallback && (
              <small>
                {browser ? "Models unavailable. Using text search. Reload to try again." : "Generation was unavailable. Showing a local excerpt."}
              </small>
            )}
            <div className="actions">
              <button onClick={() => show({ result })}>
                <PanelRight />
                Answer details
              </button>
              <span>
                {Math.round(result.trace.latency_ms)} ms
                {result.trace.cached ? " · Cached" : ""}
              </span>
              <button
                className="icon"
                aria-label="Copy answer"
                title="Copy answer"
                onClick={copy}
              >
                <Clipboard />
              </button>
              {[1, -1].map((r) => {
                const Icon = r === 1 ? ThumbsUp : ThumbsDown;
                return (
                  <button
                    key={r}
                    className="icon"
                    title={r === 1 ? "Helpful" : "Not helpful"}
                    aria-label={r === 1 ? "Helpful" : "Not helpful"}
                    aria-pressed={turn.rating === r}
                    onClick={() => vote(result.trace.id, r)}
                  >
                    <Icon />
                  </button>
                );
              })}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

function App() {
  const [view, setView] = useState("chat"),
    [docs, setDocs] = useState([]),
    [scope, setScope] = useState(""),
    [mode, setMode] = useState("rerank");
  const [history, setHistory] = useState([]),
    [current, setCurrent] = useState(null),
    [pending, setPending] = useState(null);
  const [draft, setDraft] = useState(""),
    [working, setWorking] = useState(""),
    [toast, notify] = useState(""),
    [modal, setModal] = useState(null);
  const [menu, setMenu] = useState(false),
    [collapsed, collapse] = useState(false),
    [status, setStatus] = useState("checking");
  const [drag, setDrag] = useState(false),
    [locked, setLocked] = useState(false),
    [remote, setRemote] = useState(null);
  const file = useRef(),
    field = useRef(),
    scroller = useRef();
  const busy = Boolean(working || pending);
  const active = history.find((c) => c.id === current);
  const turns = active?.turns || [];
  const empty = turns.length === 0 && !pending;
  const source = docs.find((d) => d.id === scope);
  const available = examples.filter(
    (ex) =>
      !docs.length ||
      docs.some((d) => d.filename === ex.file && (!scope || d.id === scope)),
  );
  const upload = () => file.current?.click();

  async function sync() {
    try {
      const [list, metrics] = await Promise.all([
        api("/documents"),
        api("/metrics"),
      ]);
      setDocs(list);
      setRemote(metrics.generator);
      setStatus("online");
      setLocked(false);
      return list;
    } catch (e) {
      setStatus("offline");
      throw e;
    }
  }
  useEffect(() => {
    function lock() {
      setLocked(true);
      setModal(null);
    }
    window.addEventListener("folio-locked", lock);
    sync().catch((e) => notify(e.message));
    return () => window.removeEventListener("folio-locked", lock);
  }, []);
  useEffect(() => {
    if (!toast) return;
    const timer = setTimeout(() => notify(""), 4700);
    return () => clearTimeout(timer);
  }, [toast]);
  useEffect(() => {
    function keys(e) {
      if (e.key === "Escape") {
        setMenu(false);
        setDrag(false);
      }
      if (
        (e.ctrlKey || e.metaKey) &&
        e.key.toLowerCase() === "k" &&
        !busy &&
        !modal &&
        !locked
      ) {
        e.preventDefault();
        newChat();
      }
    }
    window.addEventListener("keydown", keys);
    return () => window.removeEventListener("keydown", keys);
  });
  useEffect(() => {
    const pane = scroller.current;
    if (view === "chat" && pane) pane.scrollTop = pane.scrollHeight;
  }, [current, turns.length, pending?.partial, view]);

  function go(next) {
    setView(next);
    setMenu(false);
    setModal(null);
  }
  function newChat(id = "") {
    go("chat");
    setScope(id);
    setCurrent(null);
    setDraft("");
    setTimeout(() => field.current?.focus(), 10);
  }
  function resume(c) {
    go("chat");
    setCurrent(c.id);
    setScope(c.scope);
    setDraft("");
  }

  async function addFiles(list) {
    if (!list.length || busy) return;
    const added = [],
      errors = [];
    setModal(null);
    setMenu(false);
    try {
      for (const f of list) {
        if (
          !f.name.toLowerCase().endsWith(".pdf") ||
          f.size > 10 * 1024 * 1024
        ) {
          errors.push(f.name + " must be a PDF up to 10 MiB.");
          continue;
        }
        setWorking("Indexing " + f.name);
        const form = new FormData();
        form.append("file", f);
        try {
          added.push(await api("/documents", "POST", form, setWorking));
        } catch (e) {
          errors.push(e.message);
        }
      }
      await sync();
      if (added.length) {
        if (view === "chat") {
          setCurrent(null);
          setScope(added.length === 1 ? added[0].id : "");
        }
        notify(
          added.length +
            " PDF" +
            (added.length === 1 ? "" : "s") +
            " ready to search.",
        );
      }
      if (errors.length) notify(errors.join(" "));
    } catch (e) {
      notify(e.message);
    } finally {
      setWorking("");
    }
  }
  async function samples() {
    setWorking("Indexing three sample PDFs…");
    setModal(null);
    try {
      await api("/samples", "POST");
      await sync();
      return true;
    } catch (e) {
      notify(e.message);
      return false;
    } finally {
      setWorking("");
    }
  }
  async function remove(doc) {
    setModal(null);
    setWorking("Removing PDF…");
    try {
      await api("/documents/" + doc.id, "DELETE");
      await sync();
      setHistory(
        history.filter(
          (c) =>
            c.scope !== doc.id &&
            !c.turns.some((t) =>
              t.result.hits.some((h) => h.document_id === doc.id),
            ),
        ),
      );
      if (scope === doc.id) setScope("");
      setCurrent(null);
      notify("PDF removed from the index.");
    } catch (e) {
      notify(e.message);
    } finally {
      setWorking("");
    }
  }

  async function submit(example = null) {
    const q = (example || draft).trim();
    if (busy || !q) return;
    if (!docs.length) {
      if (!example) {
        setModal({ choose: true });
        return;
      }
      if (!(await samples())) return;
    }
    const update = (change) => setPending((t) => ({ ...t, ...change }));
    setDraft("");
    notify("");
    setPending({ question: q });
    let partial = "";
    try {
      const result = await ask(
        { question: q, document_id: scope || null, mode },
        (type, data) => {
          if (type === "progress") update({progress:data.message});
          if (type === "delta") {
            partial += data.text;
            update({ partial });
          }
          if (type === "retrieved")
            update({ progress: "Checking " + data.count + " passages…" });
        },
      );
      const id = current || result.trace.id;
      const chat = { id, scope, turns: [...turns, { question: q, result }] };
      setHistory((prev) =>
        [chat, ...prev.filter((c) => c.id !== id)].slice(0, 25),
      );
      setCurrent(id);
    } catch (e) {
      setDraft(q);
      notify(e.message);
    } finally {
      setPending(null);
    }
  }
  async function vote(id, rating) {
    try {
      await api("/feedback", "POST", { trace_id: id, rating });
      setHistory((prev) =>
        prev.map((c) => ({
          ...c,
          turns: c.turns.map((t) =>
            t.result.trace.id === id ? { ...t, rating } : t,
          ),
        })),
      );
      notify("Feedback saved.");
    } catch (e) {
      notify(e.message);
    }
  }

  const compose = (
    <Composer
      {...{
        value: draft,
        setValue: setDraft,
        mode,
        setMode,
        submit,
        upload,
        busy,
        field,
        hasFiles: !!docs.length,
      }}
    />
  );
  const openDoc = (id) => {
    setScope(id);
    setCurrent(null);
    setMenu(false);
    go("chat");
  };
  return (
    <div
      className={
        "shell" + (menu ? " open" : "") + (collapsed ? " collapsed" : "")
      }
      onDragOver={(e) => {
        e.preventDefault();
        if (
          !busy &&
          !locked &&
          !modal &&
          e.dataTransfer.types.includes("Files")
        )
          setDrag(true);
      }}
      onDragLeave={(e) => {
        if (!e.currentTarget.contains(e.relatedTarget)) setDrag(false);
      }}
      onDrop={(e) => {
        e.preventDefault();
        setDrag(false);
        if (!modal && !locked) addFiles(Array.from(e.dataTransfer.files));
      }}
    >
      <input
        hidden
        multiple
        type="file"
        ref={file}
        accept="application/pdf,.pdf"
        aria-label="Select PDFs"
        onChange={(e) => {
          addFiles(Array.from(e.target.files));
          e.target.value = "";
        }}
      />
      <Sidebar
        {...{
          view,
          go,
          docs,
          history,
          current,
          open: resume,
          newChat,
          help: () => setModal({ help: true }),
          hide: () => setMenu(false),
          busy,
        }}
      />
      {menu && (
        <button
          className="backdrop"
          aria-label="Dismiss navigation"
          onClick={() => setMenu(false)}
        />
      )}
      <main>
        <div className="topbar">
          <button
            className="icon"
            aria-label="Toggle sidebar"
            onClick={() =>
              matchMedia("(max-width: 800px)").matches
                ? setMenu(!menu)
                : collapse(!collapsed)
            }
          >
            <PanelLeft />
          </button>
          <span className="sep" />
          {view === "chat" ? (
            <label className="selector filter">
              <FolderOpen />
              <span>{source?.filename || "All documents"}</span>
              <ChevronDown />
              <select
                aria-label="Document scope"
                value={scope}
                disabled={busy}
                onChange={(e) => {
                  if (e.target.value === "manage") go("documents");
                  else openDoc(e.target.value);
                }}
              >
                <option value="">All documents</option>
                {docs.map((d) => (
                  <option value={d.id} key={d.id}>
                    {d.filename}
                  </option>
                ))}
                <option value="manage">Manage documents…</option>
              </select>
            </label>
          ) : (
            <button className="back" onClick={() => go("chat")}>
              <MessageCircle />
              Chat
            </button>
          )}
          <div className="right">
            {status === "offline" ? (
              <button
                className="link"
                onClick={() => sync().catch((e) => notify(e.message))}
              >
                Reconnect
              </button>
            ) : (
              <span className={"connection " + status}>
                <i />
                {status === "online" ? (browser ? "On device" : "API online") : "Connecting"}
              </span>
            )}
            <button
              className="icon mobile"
              title="New chat"
              aria-label="Start new chat"
              disabled={busy}
              onClick={() => newChat()}
            >
              <SquarePen />
            </button>
          </div>
        </div>
        {remote && (
          <div className="notice">
            Questions and passages go to {remote} for answer generation.
          </div>
        )}
        {view !== "chat" ? (
          <div className="scroll" key={view}>
            {view === "documents" ? (
              <Documents
                {...{
                  docs,
                  upload,
                  samples,
                  select: newChat,
                  busy,
                  remove: (doc) => setModal({ remove: doc }),
                }}
              />
            ) : (
              <Dashboard view={view} />
            )}
          </div>
        ) : empty ? (
          <div className="scroll welcome">
            <div className="home">
              <Book />
              <h1>
                Ask your <em>documents</em>
              </h1>
              <p className="intro">
                {docs.length
                  ? "Get answers with page citations from " +
                    (source
                      ? "the selected PDF."
                      : docs.length +
                        " indexed PDF" +
                        (docs.length === 1 ? "." : "s."))
                  : "Upload a PDF and get answers with exact page citations."}
              </p>
              {compose}
              {browser && <div className="browser-note"><LockKeyhole size={14} aria-hidden="true" /> Your PDFs stay in this tab and clear on refresh.</div>}
              {available.length > 0 && (
                <section className="examples">
                  <h4>
                    {docs.length
                      ? "Suggested questions"
                      : "Try a sample question"}
                  </h4>
                  <div className="examples-grid">
                    {available.map(({ icon: Icon, theme, question, file }) => (
                      <button
                        key={file}
                        disabled={busy}
                        onClick={() => submit(question)}
                      >
                        <div className="spread">
                          <span className={"tile " + theme}>
                            <Icon />
                          </span>
                          <ArrowUpRight />
                        </div>
                        <strong>{question}</strong>
                        <small>{file}</small>
                      </button>
                    ))}
                  </div>
                </section>
              )}
            </div>
          </div>
        ) : (
          <>
            <div className="scroll" ref={scroller}>
              <section className="thread">
                {[...turns, ...(pending ? [pending] : [])].map((turn, i) => (
                  <Turn key={i} {...{ turn, show: setModal, vote, notify }} />
                ))}
              </section>
            </div>
            <div className="reply-box">
              {compose}
              <small>
                {browser?"Your PDFs and chats stay in this tab until you refresh.":"Each question searches your selected documents independently."}
              </small>
            </div>
          </>
        )}
      </main>
      {drag && (
        <div className="drag">
          <Paperclip />
          Drop PDFs to index them
        </div>
      )}
      {(working || toast) && !locked && (
        <div className="toast" role="status">
          {working && <LoaderCircle className="spin" />}
          <span>{working || toast}</span>
          {!working && (
            <button aria-label="Dismiss" onClick={() => notify("")}>
              <X />
            </button>
          )}
        </div>
      )}
      {locked && (
        <Modal title="Unlock workspace">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              setKey(e.target.elements.key.value);
              notify("");
              sync().catch((e) => notify(e.message));
            }}
          >
            <p>
              This server requires an API key. It stays in memory for this tab.
            </p>
            <input
              autoFocus
              className="secret"
              type="password"
              name="key"
              aria-label="API key"
              placeholder="Workspace API key"
              required
            />
            {toast && <p role="alert">{toast}</p>}
            <button className="solid">
              <LockKeyhole />
              Unlock
            </button>
          </form>
        </Modal>
      )}
      {modal?.result && <Evidence {...modal} close={() => setModal(null)} />}
      {modal?.help && <Help close={() => setModal(null)} />}
      {modal?.choose && (
        <Modal title="Choose a source" onClose={() => setModal(null)}>
          <p>
            Add documents before asking a question. Your question will stay in
            the editor.
          </p>
          <div className="row">
            <button
              className="solid"
              onClick={() => {
                setModal(null);
                upload();
              }}
            >
              <Plus />
              Upload PDF
            </button>
            <button className="quiet" onClick={samples}>
              <Library />
              Use samples
            </button>
          </div>
        </Modal>
      )}
      {modal?.remove && (
        <Modal title="Remove this PDF?" onClose={() => setModal(null)}>
          <p>
            Removing <b>{modal.remove.filename}</b> deletes its indexed text and
            clears chats that retrieved it in this tab. Your original file stays
            on your device.
          </p>
          <div className="row">
            <button className="quiet" onClick={() => setModal(null)}>
              Cancel
            </button>
            <button className="solid red" onClick={() => remove(modal.remove)}>
              <Trash2 />
              Remove PDF
            </button>
          </div>
        </Modal>
      )}
    </div>
  );
}

createRoot(document.getElementById("root")).render(<App />);
