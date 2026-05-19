import { useCallback, useEffect, useState } from "react";
import { listDocuments, errMsg } from "./api";
import UploadPanel from "./components/UploadPanel";
import ChunksTable from "./components/ChunksTable";
import EmbeddingsView from "./components/EmbeddingsView";
import SearchPanel from "./components/SearchPanel";
import AskPanel from "./components/AskPanel";

const TABS = [
  { id: "upload", label: "Upload" },
  { id: "chunks", label: "Chunks" },
  { id: "embeddings", label: "Embeddings" },
  { id: "search", label: "Search" },
  { id: "ask", label: "Ask" },
];

export default function App() {
  const [tab, setTab] = useState("upload");
  const [documents, setDocuments] = useState([]);
  const [loadError, setLoadError] = useState(null);

  const refresh = useCallback(async () => {
    try {
      setDocuments(await listDocuments());
      setLoadError(null);
    } catch (e) {
      setLoadError(errMsg(e));
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  return (
    <div className="min-h-screen bg-gray-100 text-gray-900">
      <header className="border-b bg-white">
        <div className="mx-auto max-w-5xl px-6 py-4">
          <h1 className="text-xl font-bold">AI RAG</h1>
          <p className="text-sm text-gray-500">
            Local PDF ingestion · embeddings · semantic search
          </p>
        </div>
      </header>

      <nav className="border-b bg-white">
        <div className="mx-auto flex max-w-5xl gap-1 px-6">
          {TABS.map((t) => (
            <button
              key={t.id}
              onClick={() => setTab(t.id)}
              className={`border-b-2 px-4 py-3 text-sm font-medium ${
                tab === t.id
                  ? "border-blue-600 text-blue-600"
                  : "border-transparent text-gray-500 hover:text-gray-800"
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>
      </nav>

      <main className="mx-auto max-w-5xl px-6 py-6">
        {loadError && (
          <div className="mb-4 rounded border border-red-200 bg-red-50 p-3 text-sm text-red-700">
            Could not reach backend: {loadError}
          </div>
        )}
        <div className="rounded-lg bg-white p-6 shadow-sm">
          {tab === "upload" && (
            <UploadPanel documents={documents} onChanged={refresh} />
          )}
          {tab === "chunks" && <ChunksTable documents={documents} />}
          {tab === "embeddings" && <EmbeddingsView documents={documents} />}
          {tab === "search" && <SearchPanel documents={documents} />}
          {tab === "ask" && <AskPanel documents={documents} />}
        </div>
      </main>
    </div>
  );
}
