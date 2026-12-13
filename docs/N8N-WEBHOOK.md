# n8n Webhook Integration (Future Design Note)

`ocr-bench` keeps its CLI and JSON artifacts (`results/<run-id>/results.json` and `results/<run-id>/scores.json`) stable (`schema_version: 1`) so an external workflow runner like **n8n** can ingest benchmark results automatically without scraping Markdown.

*(No n8n workflow ships with this repo. This document is the contract for a later automation.)*

## Stable Artifact Contract

Every run writes:
1. `results/<run-id>/results.json`:
   - Top-level keys: `schema_version`, `ocr_bench_version`, `run_id`, `timestamp_utc`, `offline_mode`, `corpus_manifest_sha256`, `doc_count`, `hardware`, `config`, `engines[]`.
   - Per-engine object in `engines[]`: `engine_id`, `display`, `family`, `backend`, `version`, `notes`, `references_only`, `device_requested`, `device`, `offline_env`, `summary`, `docs[]`.
   - Per-engine `summary`: `attempted_docs`, `skipped_docs`, `total_pages`, `total_wall_sec`, `cold_sec`, `cold_s_per_page`, `warm_median_s_per_page`, `warm_mean_s_per_page`, `peak_vram_delta_mb`, `peak_vram_raw_mb`, `peak_mem_delta_mb`, `mem_kind` (`cuda-vram`, `unified-rss`, or null), `fail_empty_rate`.
   - Per-doc object in `docs[]`: `slug`, `specialty`, `is_synthetic`, `synthetic_dpi`, `pages_processed`, `wall_sec`, `s_per_page`, `is_cold`, `peak_vram_mb`, `baseline_vram_mb`, `peak_vram_delta_mb`, `exit_status`, `timed_out`, `empty_output`, `chars_extracted`, `output_md_relpath`, `output_pages_relpath`, `skipped`, `skip_reason`, `error`, `metadata`, `peak_mem_delta_mb`, `mem_kind`.
   - `hardware`: `gpu`, `vram_total_mb`, plus `platform`, `machine`, `chip`, `total_memory_gb`, `os_version` (never hostname or username).
2. `results/<run-id>/scores.json`:
   - Top-level keys: `schema_version`, `run_id`, `timestamp_utc`, `hardware`, `offline_mode`, `offline_env`, `base_weights`, `leaderboard[]`, `specialty_winners{}`, `synthetic_degradation[]`, `science_references[]`, `per_doc_scores{}` (object keyed by `engine_id` mapping to per-doc score lists).
   - Each entry in `leaderboard[]` includes `engine_id`, `display`, `backend`, `version`, `references_only`, `not_run`, `overall_score`, `active_weights`, `components`, `check_by_type`, `check_scope` (`page`, `document`, or `mixed`), `text_cer`, `teds_lite`, `math_score`, `ref_score`, `speed_vram` (containing `warm_median_s_per_page`, `peak_vram_delta_mb`, `fail_empty_rate`, etc.), and `notes`.

`ocr-bench evals rebuild` and `ocr-bench report --html` also write `results/combined/leaderboard.json` and `results/combined/report-data.json` (`schema_version` 1) from `results/evals.json`. Those files have no `timestamp_utc`. `report-data.json` is the object embedded in `results/interactive-report.html`. Per-doc rows carry metrics only, never page text or the judge blob.

> **Copyright / Privacy Note:** `results.json` and `scores.json` contain **only** metrics, timings, slugs, sanitized error strings (local absolute paths stripped before serialization), and numeric rubric scores — never full converted document text or raw page excerpts. That makes them safe to POST to an internal or external webhook.

## Suggested n8n Webhook Pattern

1. **Trigger:** n8n `Webhook` node (`POST /webhook/ocr-bench-ingest`, with an authentication header).
2. **Sender (post-run hook):** After `ocr-bench report`, optionally POST a compact payload:
   ```bash
   curl -sS -X POST "$OCR_BENCH_WEBHOOK_URL" \
     -H "Content-Type: application/json" \
     --data-binary "@results/<run-id>/scores.json"
   ```
3. **Downstream n8n nodes:**
   - **Diff against previous baseline** (Code node comparing `leaderboard[*].overall_score` and `leaderboard[*].speed_vram.warm_median_s_per_page`).
   - **Regression gate** (IF node checking if any engine regressed > 2 points or failed > 5% of docs). Protect the endpoint with a token from the environment. Do not commit that token.
   - **Notify / Store** (append to Google Sheet / Notion / Postgres / Slack summary).
