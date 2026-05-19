import { useEffect, useState } from "react";
import { listChunks, getEmbedding, errMsg } from "../api";

const PREVIEW_DIMS = 20;

export default function EmbeddingsView({ documents }) {
  const [docId, setDocId] = useState("");
  const [total, setTotal] = useState(null); // chunk count for selected doc
  const [chunkIndex, setChunkIndex] = useState(0);
  const [chunk, setChunk] = useState(null); // resolved { id, text, ... }
  const [vec, setVec] = useState(null);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);

  // When the document changes, look up how many chunks it has so the
  // index picker can be bounded.
  useEffect(() => {
    setTotal(null);
    setChunkIndex(0);
    setChunk(null);
    setVec(null);
    setError(null);
    if (!docId) return;
    listChunks({ doc_id: docId, limit: 1, offset: 0 })
      .then((res) => setTotal(res.total))
      .catch((e) => setError(errMsg(e)));
  }, [docId]);

  async function fetchVec() {
    if (!docId || total === null) return;
    if (chunkIndex < 0 || chunkIndex > total - 1) {
      setError(`Chunk index must be between 0 and ${total - 1}`);
      return;
    }
    setLoading(true);
    setError(null);
    setVec(null);
    setChunk(null);
    try {
      // Chunks are returned ordered by chunk_index, so offset == index
      // for a single document.
      const res = await listChunks({
        doc_id: docId,
        limit: 1,
        offset: chunkIndex,
      });
      const c = res.chunks[0];
      if (!c) {
        setError("No chunk at that index");
        return;
      }
      setChunk(c);
      setVec(await getEmbedding(c.id));
    } catch (e) {
      setError(errMsg(e));
    } finally {
      setLoading(false);
    }
  }

  function download() {
    const blob = new Blob([JSON.stringify(vec, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `embedding_chunk_${vec.chunk_id}.json`;
    a.click();
    URL.revokeObjectURL(url);
  }

  const preview = vec ? vec.embedding.slice(0, PREVIEW_DIMS) : [];
  const maxAbs = Math.max(1e-6, ...preview.map((v) => Math.abs(v)));

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end gap-3">
        <label className="text-sm">
          <span className="mb-1 block font-medium text-gray-700">Document</span>
          <select
            value={docId}
            onChange={(e) => setDocId(e.target.value)}
            className="rounded border border-gray-300 p-2"
          >
            <option value="">Select a document…</option>
            {documents.map((d) => (
              <option key={d.id} value={d.id}>
                #{d.id} {d.filename}
              </option>
            ))}
          </select>
        </label>

        <label className="text-sm">
          <span className="mb-1 block font-medium text-gray-700">
            Chunk index{" "}
            {total !== null && (
              <span className="font-normal text-gray-400">
                (0 – {Math.max(0, total - 1)})
              </span>
            )}
          </span>
          <input
            type="number"
            min={0}
            max={total !== null ? total - 1 : undefined}
            value={chunkIndex}
            disabled={!docId || total === null}
            onChange={(e) => setChunkIndex(Number(e.target.value))}
            onKeyDown={(e) => e.key === "Enter" && fetchVec()}
            className="w-28 rounded border border-gray-300 p-2 disabled:opacity-50"
          />
        </label>

        <button
          onClick={fetchVec}
          disabled={!docId || total === null || loading}
          className="rounded bg-blue-600 px-4 py-2 font-medium text-white disabled:opacity-50"
        >
          {loading ? "Loading…" : "Fetch vector"}
        </button>
      </div>

      {docId && total !== null && (
        <p className="text-sm text-gray-500">
          {total} chunk{total === 1 ? "" : "s"} in this document
        </p>
      )}
      {error && <p className="text-sm text-red-600">{error}</p>}

      {chunk && (
        <div className="rounded border border-gray-200 bg-gray-50 p-3 text-sm">
          <div className="mb-1 text-xs text-gray-500">
            chunk id {chunk.id} · index {chunk.chunk_index}
            {chunk.metadata?.page ? ` · page ${chunk.metadata.page}` : ""}
          </div>
          <p className="text-gray-700">
            {chunk.text.slice(0, 300)}
            {chunk.text.length > 300 ? "…" : ""}
          </p>
        </div>
      )}

      {vec && (
        <div className="space-y-4">
          <div className="flex items-center justify-between text-sm">
            <span className="text-gray-600">
              chunk #{vec.chunk_id} · {vec.dim} dimensions · showing first{" "}
              {PREVIEW_DIMS}
            </span>
            <button
              onClick={download}
              className="rounded border px-3 py-1 text-blue-600 hover:bg-blue-50"
            >
              Download full vector (JSON)
            </button>
          </div>

          <div className="space-y-1 rounded border border-gray-200 p-3">
            {preview.map((v, i) => (
              <div key={i} className="flex items-center gap-2 text-xs">
                <span className="w-8 text-right text-gray-400">{i}</span>
                <div className="relative h-4 flex-1 bg-gray-100">
                  <div
                    className={`absolute top-0 h-4 ${
                      v >= 0 ? "left-1/2 bg-blue-500" : "right-1/2 bg-red-400"
                    }`}
                    style={{ width: `${(Math.abs(v) / maxAbs) * 50}%` }}
                  />
                  <div className="absolute left-1/2 h-4 w-px bg-gray-300" />
                </div>
                <span className="w-20 text-right tabular-nums text-gray-600">
                  {v.toFixed(5)}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
