import { api } from "./client";

/* ---------------- Auth ---------------- */
export const authApi = {
  signup: (body) => api.post("/api/auth/signup", body).then((r) => r.data),
  login: (body) => api.post("/api/auth/login", body).then((r) => r.data),
  me: () => api.get("/api/auth/me").then((r) => r.data),
  updateMe: (body) => api.patch("/api/auth/me", body).then((r) => r.data),
};

/* ---------------- Founder ---------------- */
export const founderApi = {
  meta: () => api.get("/api/meta").then((r) => r.data),
  startups: () => api.get("/api/startups").then((r) => r.data),
  submit: (form) => api.post("/api/pitches", form).then((r) => r.data),
  resubmit: (id, form) => api.post(`/api/pitches/${id}/resubmit`, form).then((r) => r.data),
  list: () => api.get("/api/pitches").then((r) => r.data),
  get: (id) => api.get(`/api/pitches/${id}`).then((r) => r.data),
  retry: (id) => api.post(`/api/pitches/${id}/retry`).then((r) => r.data),
  rematch: (id) => api.post(`/api/pitches/${id}/rematch`).then((r) => r.data),
  interview: (id) => api.get(`/api/pitches/${id}/interview`).then((r) => r.data),
  answer: (id, question_id, answer) => api.post(`/api/pitches/${id}/interview/answer`, { question_id, answer }).then((r) => r.data),
  skip: (id, question_id) => api.post(`/api/pitches/${id}/interview/skip`, { question_id }).then((r) => r.data),
  completeInterview: (id) => api.post(`/api/pitches/${id}/interview/complete`).then((r) => r.data),
};

/* ---------------- Investor ---------------- */
export const investorApi = {
  profile: () => api.get("/api/investor/profile").then((r) => r.data),
  saveProfile: (body) => api.put("/api/investor/profile", body).then((r) => r.data),
  pitches: (status) => api.get("/api/investor/pitches", { params: status ? { status } : {} }).then((r) => r.data),
  stats: () => api.get("/api/investor/stats").then((r) => r.data),
  review: (id) => api.get(`/api/investor/pitches/${id}`).then((r) => r.data),
  decide: (id, body) => api.post(`/api/investor/pitches/${id}/decision`, body).then((r) => r.data),
  schedule: (id, body) => api.post(`/api/investor/pitches/${id}/meeting`, body).then((r) => r.data),
};

/* ---------------- Shared ---------------- */
export const meetingsApi = {
  list: () => api.get("/api/meetings").then((r) => r.data),
  cancel: (id) => api.post(`/api/meetings/${id}/cancel`).then((r) => r.data),
};

export const adminApi = {
  settings: () => api.get("/api/admin/settings").then((r) => r.data),
  saveSettings: (body) => api.put("/api/admin/settings", body).then((r) => r.data),
  stats: () => api.get("/api/admin/stats").then((r) => r.data),
  runTimeouts: () => api.post("/api/admin/run-timeouts").then((r) => r.data),
};

export async function downloadDocument(pitchId, doc) {
  const r = await api.get(`/api/pitches/${pitchId}/documents/${doc.id}`, { responseType: "blob" });
  const url = URL.createObjectURL(r.data);
  const a = document.createElement("a");
  a.href = url;
  a.download = doc.filename;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}

/* ---------------- Legacy prototype API (kept for compatibility) ---------------- */
export const validatePitch = (pitchText) => api.post("/validate", { pitch_text: pitchText }).then((r) => r.data);
export const getQuestions = (pitchText) => api.post("/questions", { pitch_text: pitchText }).then((r) => r.data);
export const uploadPitch = (file) => {
  const fd = new FormData();
  fd.append("file", file);
  return api.post("/upload-pitch", fd).then((r) => r.data);
};
