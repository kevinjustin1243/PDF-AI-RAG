import { useState } from "react";
import { search, errMsg } from "../api";

export default function SearchPanel({ documents }) {
  const [query, setQuery] = useState("");
  const [topK, setTopK] = useState(5);
  const [docId, setDocId] = useState("");
  const [hits, setHits] = useState(null);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);

  async function run() {
    if (!query.trim()) return;
    setLoading(true);
    setError(null);
    setHits(null);
    try {
      const res = await search({
        query: query.trim(),
        top_k: topK,
        doc_id: docId || undefined,
      });
      setHits(res.hits);
    } catch (e) {
      setError(errMsg(e));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex gap-2">
        <input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && run()}
          placeholder="Ask something about the ingested documents…"
          className="flex-1 rounded border border-gray-300 p-2"
        />
        <button
          onClick={run}
          disabled={loading || !query.trim()}
          className="rounded bg-blue-600 px-5 py-2 font-medium text-white disabled:opacity-50"
        >
          {loading ? "Searching…" : "Search"}
        </button>
      </div>

      <div className="flex flex-wrap items-end gap-4">
        <label className="text-sm">
          <span className="mb-1 block font-medium text-gray-700">
            top_k: {topK}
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

      {hits && hits.length === 0 && (
        <p className="text-sm text-gray-500">
          No results. Have you ingested and embedded any documents?
        </p>
      )}

      <ul className="space-y-3">
        {hits?.map((h) => (
          <li
            key={h.chunk_id}
            className="rounded border border-gray-200 p-3 text-sm"
          >
            <div className="mb-1 flex justify-between text-xs text-gray-500">
              <span>
                doc #{h.doc_id} · chunk {h.chunk_index} · id {h.chunk_id}
                {h.metadata?.page ? ` · page ${h.metadata.page}` : ""}
              </span>
              <span className="font-mono">
                score {h.score.toFixed(4)}
              </span>
            </div>
            <div className="mb-2 h-1.5 w-full overflow-hidden rounded bg-gray-200">
              <div
                className="h-full bg-green-500"
                style={{
                  width: `${Math.max(0, Math.min(1, h.score)) * 100}%`,
                }}
              />
            </div>
            <p className="text-gray-800">{h.text}</p>
          </li>
        ))}
      </ul>
    </div>
  );
}
