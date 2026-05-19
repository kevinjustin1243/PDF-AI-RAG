import { useRef, useState } from "react";
import { uploadDocument, deleteDocument, getJob, errMsg } from "../api";

const POLL_MS = 1200;
const PHASE_LABEL = {
  pending: "Queued…",
  extracting: "Extracting PDF text…",
  chunking: "Chunking…",
  storing: "Storing chunks…",
  embedding: "Embedding",
  done: "Done",
  error: "Failed",
};

const STRATEGIES = ["fixed", "sentence", "sliding_window"];

export default function UploadPanel({ documents, onChanged }) {
  const [file, setFile] = useState(null);
  const [strategy, setStrategy] = useState("fixed");
  const [chunkSize, setChunkSize] = useState(512);
  const [overlap, setOverlap] = useState(64);
  const [maxSentences, setMaxSentences] = useState(5);
  const [windowSize, setWindowSize] = useState(512);
  const [stepSize, setStepSize] = useState(256);
  const [uploadPct, setUploadPct] = useState(null); // file → server bytes
  const [job, setJob] = useState(null); // server-side ingestion progress
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [dragOver, setDragOver] = useState(false);
  const inputRef = useRef(null);

  function pick(f) {
    if (f && f.name.toLowerCase().endsWith(".pdf")) {
      setFile(f);
      setError(null);
    } else {
      setError("Please choose a .pdf file");
    }
  }

  async function submit() {
    if (!file) return;
    setError(null);
    setBusy(true);
    setJob(null);
    setUploadPct(0);
    try {
      const { job_id } = await uploadDocument(
        file,
        {
          strategy,
          chunk_size: chunkSize,
          overlap,
          max_sentences: maxSentences,
          window_size: windowSize,
          step_size: stepSize,
        },
        setUploadPct
      );
      setUploadPct(100);
      await pollJob(job_id);
    } catch (e) {
      setError(errMsg(e));
      setBusy(false);
      setUploadPct(null);
    }
  }

  // Poll the background ingestion job until it finishes or fails.
  function pollJob(jobId) {
    return new Promise((resolve) => {
      const tick = async () => {
        try {
          const j = await getJob(jobId);
          setJob(j);
          if (j.status === "done") {
            setFile(null);
            setUploadPct(null);
            setBusy(false);
            if (inputRef.current) inputRef.current.value = "";
            onChanged();
            // Briefly leave the "Done" state visible, then clear it.
            setTimeout(() => setJob(null), 2500);
            resolve();
          } else if (j.status === "error") {
            setError(j.error || "Ingestion failed");
            setBusy(false);
            setUploadPct(null);
            resolve();
          } else {
            setTimeout(tick, POLL_MS);
          }
        } catch (e) {
          setError(errMsg(e));
          setBusy(false);
          setUploadPct(null);
          resolve();
        }
      };
      tick();
    });
  }

  async function remove(id) {
    try {
      await deleteDocument(id);
      onChanged();
    } catch (e) {
      setError(errMsg(e));
    }
  }

  return (
    <div className="space-y-6">
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragOver(true);
        }}
        onDragLeave={() => setDragOver(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragOver(false);
          pick(e.dataTransfer.files?.[0]);
        }}
        onClick={() => inputRef.current?.click()}
        className={`cursor-pointer rounded-lg border-2 border-dashed p-10 text-center transition ${
          dragOver ? "border-blue-500 bg-blue-50" : "border-gray-300 bg-gray-50"
        }`}
      >
        <input
          ref={inputRef}
          type="file"
          accept="application/pdf"
          className="hidden"
          onChange={(e) => pick(e.target.files?.[0])}
        />
        {file ? (
          <p className="font-medium text-gray-800">{file.name}</p>
        ) : (
          <p className="text-gray-500">
            Drag &amp; drop a PDF here, or click to browse
          </p>
        )}
      </div>

      <div className="grid grid-cols-2 gap-4">
        <label className="text-sm">
          <span className="mb-1 block font-medium text-gray-700">Strategy</span>
          <select
            value={strategy}
            onChange={(e) => setStrategy(e.target.value)}
            className="w-full rounded border border-gray-300 p-2"
          >
            {STRATEGIES.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
        </label>

        {strategy === "fixed" && (
          <>
            <Slider label={`chunk_size: ${chunkSize}`} min={64} max={2048} step={32} value={chunkSize} onChange={setChunkSize} />
            <Slider label={`overlap: ${overlap}`} min={0} max={chunkSize - 32} step={16} value={overlap} onChange={setOverlap} />
          </>
        )}
        {strategy === "sentence" && (
          <Slider label={`max_sentences: ${maxSentences}`} min={1} max={20} step={1} value={maxSentences} onChange={setMaxSentences} />
        )}
        {strategy === "sliding_window" && (
          <>
            <Slider label={`window_size: ${windowSize}`} min={64} max={2048} step={32} value={windowSize} onChange={setWindowSize} />
            <Slider label={`step_size: ${stepSize}`} min={16} max={windowSize} step={16} value={stepSize} onChange={setStepSize} />
          </>
        )}
      </div>

      <button
        onClick={submit}
        disabled={!file || busy}
        className="rounded bg-blue-600 px-4 py-2 font-medium text-white disabled:opacity-50"
      >
        {busy ? "Ingesting…" : "Upload & ingest"}
      </button>

      <ProgressView uploadPct={uploadPct} job={job} />
      {error && <p className="text-sm text-red-600">{error}</p>}

      <div>
        <h3 className="mb-2 font-semibold text-gray-800">
          Ingested documents ({documents.length})
        </h3>
        <ul className="divide-y rounded border border-gray-200">
          {documents.length === 0 && (
            <li className="p-3 text-sm text-gray-500">Nothing ingested yet.</li>
          )}
          {documents.map((d) => (
            <li key={d.id} className="flex items-center justify-between p-3 text-sm">
              <span>
                <span className="font-medium">#{d.id} {d.filename}</span>{" "}
                <span className="text-gray-500">
                  · {d.page_count}p · {d.strategy}
                </span>
              </span>
              <button
                onClick={() => remove(d.id)}
                className="text-red-600 hover:underline"
              >
                delete
              </button>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}

function Slider({ label, min, max, step, value, onChange }) {
  return (
    <label className="text-sm">
      <span className="mb-1 block font-medium text-gray-700">{label}</span>
      <input
        type="range"
        min={min}
        max={max}
        step={step}
        value={value}
        onChange={(e) => onChange(Number(e.target.value))}
        className="w-full"
      />
    </label>
  );
}

function Bar({ pct, color = "bg-blue-600", pulse = false }) {
  return (
    <div className="h-2 w-full overflow-hidden rounded bg-gray-200">
      <div
        className={`h-full ${color} transition-all ${pulse ? "animate-pulse" : ""}`}
        style={{ width: `${pct}%` }}
      />
    </div>
  );
}

function ProgressView({ uploadPct, job }) {
  // Phase 1: file bytes still streaming to the server.
  if (!job && uploadPct !== null && uploadPct < 100) {
    return (
      <div className="space-y-1">
        <p className="text-sm text-gray-600">Uploading file… {uploadPct}%</p>
        <Bar pct={uploadPct} />
      </div>
    );
  }
  if (!job) return null;

  const label = PHASE_LABEL[job.status] ?? job.status;

  if (job.status === "done") {
    return (
      <div className="space-y-1">
        <p className="text-sm text-green-700">
          ✓ Done — {job.total_chunks} chunks, {job.embedded_chunks} embedded
        </p>
        <Bar pct={100} color="bg-green-500" />
      </div>
    );
  }
  if (job.status === "error") return null; // surfaced via the error line

  // Embedding has real counts → determinate bar.
  if (job.status === "embedding" && job.total_chunks > 0) {
    const pct = Math.round((job.embedded_chunks / job.total_chunks) * 100);
    return (
      <div className="space-y-1">
        <p className="text-sm text-gray-600">
          {label} {job.embedded_chunks} / {job.total_chunks} chunks ({pct}%)
        </p>
        <Bar pct={pct} />
      </div>
    );
  }

  // pending / extracting / chunking / storing → indeterminate pulse.
  return (
    <div className="space-y-1">
      <p className="text-sm text-gray-600">{label}</p>
      <Bar pct={100} color="bg-blue-400" pulse />
    </div>
  );
}
