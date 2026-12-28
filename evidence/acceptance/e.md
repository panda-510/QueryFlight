## E — Baselines and CI

**Fresh packaged verification, PASS.** Four Chromium cases passed in 5.0 s against the fresh Compose installation at 1440 × 1100 and emulated 390 × 844. The focused Baselines spec used a temporary copy to export JSON and relocate evidence. The product and test assertions were unchanged.

- Created a baseline via keyboard from a real eager orders trace, selected a lazy trace and reviewed [the deliberate failure](e-budget.png). Two versus six queries gave a delta of four and a 200% regression. The absolute maximum of two correctly failed. A subsequent eager trace passed. Dismissing clear preserved the reference. Confirmed reimport worked. Missing required HTTP latency was inconclusive and a cross-source comparison incompatible.
- Inline accessible errors blocked invalid POSTs. Blank, whitespace and malformed labels, missing limits, out-of-bounds percentages, underflow and lossy decimals were rejected. Zero passed, survived reload and disappeared after removing the rule and reloading. No unexpected page errors or horizontal overflow in the comparison.
- Extracted both portable snapshots from the desktop JSON report and validated the reference and reconstructed policy via the installed CLI. Offline gate returned 5 and reproduced the entire metric row, with a Markdown summary. A maximum of six passed compare at equality, exit 0. Required p95 on SQL traces returned 6, inconclusive. HTTP versus runtime returned 6, incompatible. No SQL statement or credential markers were detected in the sampled JSON.
- Reviewed the PR workflow against the CI guide. The healthy gate uses base-branch policy and propagates failure. Controlled regressions exercise expected nonzero exits. Remote workflow evidence is reused. No new CI workflow was triggered.

No new defect identified. These are single-request runtime snapshots, useful for query counts and insufficient for statistically robust latency conclusions.
