import axios from "axios";

// Backend base URL. Override at build time with VITE_API_BASE if needed.
const baseURL = import.meta.env.VITE_API_BASE ?? "http://localhost:8000";

const client = axios.create({ baseURL });

// Returns { job_id, status } immediately; ingestion runs in the
// background. Poll getJob(job_id) for progress.
export async function uploadDocument(file, params, onProgress) {
  const form = new FormData();
  form.append("file", file);
  Object.entries(params).forEach(([k, v]) => form.append(k, v));
  const { data } = await client.post("/upload", form, {
    onUploadProgress: (e) => {
      if (onProgress && e.total) onProgress(Math.round((e.loaded / e.total) * 100));
    },
  });
  return data;
}

export async function getJob(jobId) {
  const { data } = await client.get(`/jobs/${jobId}`);
  return data;
}

export async function listDocuments() {
  const { data } = await client.get("/documents");
  return data;
}

export async function deleteDocument(id) {
  const { data } = await client.delete(`/documents/${id}`);
  return data;
}

export async function listChunks({ doc_id, page, limit = 25, offset = 0 } = {}) {
  const { data } = await client.get("/chunks", {
    params: { doc_id, page, limit, offset },
  });
  return data;
}

export async function getChunk(id) {
  const { data } = await client.get(`/chunks/${id}`);
  return data;
}

export async function getEmbedding(chunkId) {
  const { data } = await client.get(`/embeddings/${chunkId}`);
  return data;
}

export async function search({ query, top_k = 5, doc_id, page }) {
  const { data } = await client.post("/search", { query, top_k, doc_id, page });
  return data;
}

// Returns { job_id, status }; generation runs in the background.
// Poll getAnswer(job_id) for status/answer/sources.
export async function askQuestion({ query, top_k = 5, doc_id, page }) {
  const { data } = await client.post("/answer", { query, top_k, doc_id, page });
  return data;
}

export async function getAnswer(jobId) {
  const { data } = await client.get(`/answer/${jobId}`);
  return data;
}

export async function getLLMConfig() {
  const { data } = await client.get("/llm/config");
  return data;
}

export async function setLLMConfig(active) {
  const { data } = await client.post("/llm/config", { active });
  return data;
}

// Normalize Axios errors into a readable message for the UI.
export function errMsg(e) {
  return (
    e?.response?.data?.detail ??
    e?.message ??
    "Request failed — is the backend running on :8000?"
  );
}
