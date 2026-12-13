# 0.7 – Zero-API-cost bilingual tutor

- Default hybrid retrieval combines BM25 lexical scoring and sparse hashed character n-gram cosine vectors through reciprocal rank fusion. This runs in the existing FastAPI process, no API keys, models, GPU, additional service, or paid infrastructure.
- The modest Marathi/English alias dictionary expands common MPSC concepts; it is not machine translation or neural multilingual semantic understanding.
- Only currently reviewed sources and reviewed non-demo MCQs may be retrieved. Database revocation takes effect on the next query; bounded process caches contain content only. Source citations retain provenance. Exact reviewed stems can return recorded option and review explanation, conflicting exact matches abstain; other questions get a source excerpt or related question, not a generated or guessed answer.
- Unrelated queries and empty reviewed corpora abstain. Student API exposes the reviewed count; admins can warm the local index.
- External neural embeddings and Gemini/OpenAI generation require the explicit owner switch ALLOW_BILLABLE_AI=true plus credentials; remote indexing also requires ENABLE_VECTOR_RAG=true. Defaults are off. No payment configuration changes.
- Local tutor is extractive, not an LLM. Open-ended reasoning, broad cross-lingual paraphrasing and explanations not in source material are not promised. Test against educator-labelled evidence before commercial release.
- Private PYQ files are not committed or imported automatically. Only owner-approved content with sufficient provenance may be published.
- Regression: run `pytest -q --disable-warnings`, `node --check static/app.js`, and `python scripts/browser_smoke.py` (Playwright Chromium required). Browser smoke uses a disposable SQLite database.

## 0.7.1
- Direct, bounded arithmetic calculations, percentages and explicit comma-separated averages in Marathi and English. Exact reviewed matches/conflicts take priority. Results are clearly labeled as calculations, not official answers. No eval or external API calls. Unsupported and ambiguous prompts continue through the evidence-gated tutor.
