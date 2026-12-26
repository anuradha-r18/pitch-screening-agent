# Original prototype (reference only)

These are the first-version scripts (single-file FastAPI app, Chroma RAG, text-parsed Gemini output).
They have been superseded by `backend/` and are not imported by it. The stateless endpoints
(`/validate`, `/questions`, `/check-answers`, `/upload-pitch`) are still served by `backend/app/api/routes/legacy.py`
with the same request/response contracts.
