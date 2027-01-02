# GridShield 2.0 development plan

Preserve V1 at commit 431ff9b and its external backup. Keep the notebook, models, sample data and numerical checks unchanged. No publication or model promotion. Execute in order and record evidence in PROJECT_STATUS.md. Recheck integrated paths after dependent phases land.

- [x] 0. Audit files, hash models, verify backup, establish Windows baseline.
- [x] 1. Design local SVG brand, shell, theme tokens and navigation. Check assets and JS syntax.
- [x] 2. Build overview, input preview, real inference, bounded batches and result views. Check model parity.
- [x] 3. Build observed-only charts, simulations and TreeSHAP explanations. Test missing data and isolation.
- [x] 4. Persist optional records in SQLite with transactions, history and retention. Exercise database round trips.
- [x] 5. Protect routes, sessions, accounts and settings. Verify administrator, officer and viewer access.
- [x] 6. Implement case history and reports. Inspect rendered PDFs and verify downloads.
- [x] 7. Separate research, runtime, experiment and verification data. Check metrics against documented totals.
- [x] 8. Implement independent V2 experiments and Colab entry point. Run development fixtures. Full evaluation needs licensed SGCC data.
- [x] 9. Run API, role, regression, browser and viewport suites. Repair issues and retain screenshots.
- [ ] 10. Write engineering docs, diagrams, operator guide, case study and viva material. Check links.
- [ ] 11. Prepare Windows tools, repository exclusions and deployment files. Check contents and launch paths.
- [ ] 12. Exercise final server and tests. Recheck hashes and publish local verification report.

## Audit

V1 was a single-page, single-record, stateless Python HTTP server. It supported CSV and JSON, three demos, basic multiplier simulation, JSON download and grouped TreeSHAP. It lacked accounts, history, workflow, reports, bulk handling and model management. No case study PDF or full training CSV was present in the checkout. The old launcher reinstalls dependencies and the README has a stray UTF-16 tail. The legacy notebook contains repeated cleaning and early diagnostics with different splits. Use only the final pipeline as the contract. See docs/MODEL_TRAINING.md for the detailed audit.
