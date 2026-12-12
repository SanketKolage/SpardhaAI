# Release 0.4
- Private candidate import/review/convert queue; conversion creates an unpublished question. No OCR answer is automatically promoted.
- Optional semantic retrieval: owner-enabled OpenAI embeddings indexed from reviewed documents; hashes exclude obsolete/unpublished data. Lexical and vector rankings fused; fallback is credential-free lexical. Tutor still tries Gemini then OpenAI. No live-provider calls have been tested or enabled.
- Daily attempt analytics, mock completion count and combined Group B/C exam filter.
- Parallel OCR and candidate extraction scripts use private files on owner infrastructure. Start with MPSC; run Talathi next. All results require human review.
- This is a free public beta, not a commercial-ready service; payment provider test mode and owner enrollment require configuration, email verification/recovery and infrastructure/monitoring hardening are outstanding.
- 0.4.1 includes an optional short-lived write-only private bulk staging capability. It is disabled by default, requires a 32+ character secret and an explicit UTC epoch expiration, and does not grant authentication, read access, review or publication rights. Clear the token and expiry after staging. Do not store the token in Git or artifacts.
