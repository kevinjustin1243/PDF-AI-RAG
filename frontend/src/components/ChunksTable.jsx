import { Fragment, useEffect, useState } from "react";
import { listChunks, errMsg } from "../api";

const LIMIT = 25;

export default function ChunksTable({ documents }) {
  const [docId, setDocId] = useState("");
  const [page, setPage] = useState("");
  const [offset, setOffset] = useState(0);
  const [data, setData] = useState({ total: 0, chunks: [] });
  const [expanded, setExpanded] = useState(null);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);

  async function load() {
    setLoading(true);
    setError(null);
    try {
      const res = await listChunks({
        doc_id: docId || undefined,
        page: page || undefined,
        limit: LIMIT,
        offset,
      });
      setData(res);
    } catch (e) {
      setError(errMsg(e));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [docId, page, offset]);

  function resetAndFilter(setter) {
    return (v) => {
      setOffset(0);
      setter(v);
    };
  }

  const pageCount = Math.ceil(data.total / LIMIT) || 1;
  const curPage = Math.floor(offset / LIMIT) + 1;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end gap-4">
        <label className="text-sm">
          <span className="mb-1 block font-medium text-gray-700">Document</span>
          <select
            value={docId}
            onChange={(e) => resetAndFilter(setDocId)(e.target.value)}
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
        <label className="text-sm">
          <span className="mb-1 block font-medium text-gray-700">
            Source page
          </span>
          <input
            type="number"
            min={1}
            value={page}
            placeholder="any"
            onChange={(e) => resetAndFilter(setPage)(e.target.value)}
            className="w-24 rounded border border-gray-300 p-2"
          />
        </label>
        <span className="text-sm text-gray-500">
          {data.total} chunk{data.total === 1 ? "" : "s"}
        </span>
      </div>

      {error && <p className="text-sm text-red-600">{error}</p>}

      <div className="overflow-hidden rounded border border-gray-200">
        <table className="w-full text-left text-sm">
          <thead className="bg-gray-50 text-gray-600">
            <tr>
              <th className="w-16 p-2">ID</th>
              <th className="w-16 p-2">Doc</th>
              <th className="w-16 p-2">Idx</th>
              <th className="p-2">Text</th>
              <th className="w-24 p-2">Metadata</th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {data.chunks.length === 0 && !loading && (
              <tr>
                <td colSpan={5} className="p-4 text-center text-gray-500">
                  No chunks.
                </td>
              </tr>
            )}
            {data.chunks.map((c) => (
              <Fragment key={c.id}>
                <tr className="align-top">
                  <td className="p-2 text-gray-500">{c.id}</td>
                  <td className="p-2 text-gray-500">{c.doc_id}</td>
                  <td className="p-2 text-gray-500">{c.chunk_index}</td>
                  <td className="p-2">{c.text}</td>
                  <td className="p-2">
                    <button
                      onClick={() =>
                        setExpanded(expanded === c.id ? null : c.id)
                      }
                      className="text-blue-600 hover:underline"
                    >
                      {expanded === c.id ? "hide" : "view"}
                    </button>
                  </td>
                </tr>
                {expanded === c.id && (
                  <tr>
                    <td colSpan={5} className="bg-gray-50 p-2">
                      <pre className="overflow-x-auto text-xs text-gray-700">
                        {JSON.stringify(c.metadata, null, 2)}
                      </pre>
                    </td>
                  </tr>
                )}
              </Fragment>
            ))}
          </tbody>
        </table>
      </div>

      <div className="flex items-center justify-between text-sm">
        <button
          disabled={offset === 0}
          onClick={() => setOffset(Math.max(0, offset - LIMIT))}
          className="rounded border px-3 py-1 disabled:opacity-40"
        >
          ← Prev
        </button>
        <span className="text-gray-600">
          Page {curPage} / {pageCount}
        </span>
        <button
          disabled={offset + LIMIT >= data.total}
          onClick={() => setOffset(offset + LIMIT)}
          className="rounded border px-3 py-1 disabled:opacity-40"
        >
          Next →
        </button>
      </div>
    </div>
  );
}
