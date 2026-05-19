import { Fragment, useEffect, useState } from "react";
import {
  askQuestion,
  getAnswer,
  getLLMConfig,
  setLLMConfig,
  errMsg,
} from "../api";

const POLL_MS = 1500;
const PHASE = {
  pending: "Queued…",
  retrieving: "Retrieving relevant chunks…",
  generating: "Generating answer (slow on CPU — hang tight)…",
  done: "Done",
  error: "Failed",
};

export default function AskPanel({ documents }) {
  const [query, setQuery] = useState("");
  const [topK, setTopK] = useState(5);
  const [docId, setDocId] = useState("");
  const [job, setJob] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [showSources, setShowSources] = useState(false);
  const [llm, setLlm] = useState(null); // { active, options }
  const [switching, setSwitching] = useState(false);

  useEffect(() => {
    getLLMConfig()
      .then(setLlm)
      .catch((e) => setError(errMsg(e)));
  }, []);

  async function changeModel(id) {
    setError(null);
    setSwitching(true);
    try {
      setLlm(await setLLMConfig(id));
    } catch (e) {
      setError(errMsg(e));
    } finally {
      setSwitching(false);
    }
  }

  const activeOpt = llm?.options.find((o) => o.id === llm.active);

  function poll(jobId) {
    const tick = async () => {
      try {
        const j = await getAnswer(jobId);
        setJob(j);
        if (j.status === "done") {
          setBusy(false);
        } else if (j.status === "error") {
          setError(j.error || "Generation failed");
          setBusy(false);
        } else {
          setTimeout(tick, POLL_MS);
        }
      } catch (e) {
        setError(errMsg(e));
        setBusy(false);
      }
    };
    tick();
  }

  async function run() {
    if (!query.trim()) return;
    setError(null);
    setJob(null);
    setShowSources(false);
    setBusy(true);
    try {
      const { job_id } = await askQuestion({
        query: query.trim(),
        top_k: topK,
        doc_id: docId || undefined,
      });
      poll(job_id);
    } catch (e) {
      setError(errMsg(e));
      setBusy(false);
    }
  }

  return (
    <div className="space-y-4">
      {llm && (
        <div className="rounded border border-gray-200 bg-gray-50 p-3">
          <div className="flex flex-wrap items-center gap-3">
            <label className="text-sm font-medium text-gray-700">
              Model
            </label>
            <select
              value={llm.active}
              disabled={switching || busy}
              onChange={(e) => changeModel(e.target.value)}
              className="rounded border border-gray-300 p-2 text-sm disabled:opacity-50"
            >
              {llm.options.map((o) => (
                <option key={o.id} value={o.id} disabled={!o.available}>
                  {o.label}
                  {o.available ? "" : ` — unavailable (${o.unavailable_reason})`}
                </option>
              ))}
            </select>
            {switching && (
              <span className="text-xs text-gray-500">switching…</span>
            )}
          </div>
          {activeOpt && (
            <p className="mt-1 text-xs text-gray-500">
              {activeOpt.model} · {activeOpt.note}. Switching reloads on the
              next question (first answer is slower).
            </p>
          )}
        </div>
      )}

      <div className="flex gap-2">
        <input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && !busy && run()}
          placeholder="Ask a question — the LLM answers from retrieved chunks…"
          className="flex-1 rounded border border-gray-300 p-2"
        />
        <button
          onClick={run}
          disabled={busy || !query.trim()}
          className="rounded bg-blue-600 px-5 py-2 font-medium text-white disabled:opacity-50"
        >
          {busy ? "Working…" : "Ask"}
        </button>
      </div>

      <div className="flex flex-wrap items-end gap-4">
        <label className="text-sm">
          <span className="mb-1 block font-medium text-gray-700">
            chunks used (top_k): {topK}
          </span>
          <input
            type="range"
            min={1}
            max={20}
            value={topK}
            onChange={(e) => setTopK(Number(e.target.value))}
          />
        </label>
        <label className="text-sm">
          <span className="mb-1 block font-medium text-gray-700">
            Restrict to document
          </span>
          <select
            value={docId}
            onChange={(e) => setDocId(e.target.value)}
            className="rounded border border-gray-300 p-2"
          >
            <option value="">All documents</option>
            {documents.map((d) => (
              <option key={d.id} value={d.id}>
                #{d.id} {d.filename}
              </option>
            ))}
          </select>
        </label>
      </div>

      {error && <p className="text-sm text-red-600">{error}</p>}

      {job && job.status !== "done" && job.status !== "error" && (
        <div className="space-y-1">
          <p className="text-sm text-gray-600">
            {PHASE[job.status] ?? job.status}
          </p>
          <div className="h-2 w-full overflow-hidden rounded bg-gray-200">
            <div className="h-full w-full animate-pulse bg-blue-400" />
          </div>
        </div>
      )}

      {job?.status === "done" && (
        <div className="space-y-4">
          <div className="rounded-lg border border-gray-200 bg-gray-50 p-4">
            <p className="whitespace-pre-wrap text-gray-900">{job.answer}</p>
          </div>

          {job.sources?.length > 0 && (
            <div>
              <button
                onClick={() => setShowSources((s) => !s)}
                className="text-sm text-blue-600 hover:underline"
              >
                {showSources ? "Hide" : "Show"} {job.sources.length} source
                chunk{job.sources.length === 1 ? "" : "s"}
              </button>
              {showSources && (
                <ul className="mt-2 space-y-2">
                  {job.sources.map((s, i) => (
                    <Fragment key={s.chunk_id}>
                      <li className="rounded border border-gray-200 p-3 text-sm">
                        <div className="mb-1 flex justify-between text-xs text-gray-500">
                          <span>
                            [{i + 1}] doc #{s.doc_id} · chunk {s.chunk_index}
                            {s.metadata?.page
                              ? ` · page ${s.metadata.page}`
                              : ""}
                          </span>
                          <span className="font-mono">
                            score {s.score.toFixed(4)}
                          </span>
                        </div>
                        <p className="text-gray-800">{s.text}</p>
                      </li>
                    </Fragment>
                  ))}
                </ul>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
