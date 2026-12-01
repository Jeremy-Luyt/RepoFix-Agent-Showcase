# Synthetic development benchmark v1 — frozen protocol

Frozen 2026-12-01 before paid evaluation. Functional role: implementer/evaluator. Risk R2 for interpretation, R1 for local code; public release requires separate credential/history checks. User authorized completion, bounded API usage and a public showcase; model tools remain read-only.

## Question and hypotheses

Does repository tool use improve defect localization over direct full-code prompting on these 24 authored examples? H1: it helps; H2: it is equivalent at higher cost; H3: protocol/tool failures make it worse. No outcome is assumed. KEEP the benchmark if it runs reproducibly; do not claim an Agent advantage unless the paired evidence supports it.

## Data integrity and controls

24 synthetic Python repositories, 18 defective and 6 contract-correct controls. Each has module.py and README.md. IDs do not encode labels. Ground truth, probes, line labels and this protocol are OUTSIDE the root accessible to Agent. Developer-only validator verifies hashes and checks fixed probes against authored source. Baseline receives exactly the same permitted, redacted files with line numbers. No external project data or credentials are sent.

Gate: PASS-WITH-LIMITATIONS. These are deliberately small development examples, six clean controls mirror bug families, and the author also reviews results. They are not independent real-world repositories, held-out data, or a benchmark leaderboard. The earlier arithmetic-mean smoke case is not reused as a defective sample. No tuning or prompt revision after looking at full results.

## Experimental contract

Model alias deepseek-flash, non-thinking mode, max output 4096 tokens per request, provider default sampling, one attempt per arm per case. Frozen Agent implementation from commit bcb43665d877bb8c42ede7b1550f448fd658ab70; no source changes for this evaluation. Agent: up to 6 rounds, 12 tools, same four read-only tools. Direct baseline: one request with all code attached, no tools. This is a deployment-cost comparison, NOT equal-compute isolation: extra iterative model calls are part of the Agent intervention. Report the actual compute difference.

Deterministic case order; alternate Agent-first and Direct-first to reduce cache/time-order bias. Up to two independent case pairs run concurrently; per case arms run sequentially. No automatic retry. Resume only skips already-recorded arms; does not rerun failures. Pilot cases 01 and 19 count in the final set and are not rerun. Stop if authentication fails, service usage is unavailable, or global request/token reservation budget is exceeded. Run cap: 192 requests, 400000 total tokens including conservative per-request UTF-8-byte input plus 4096-token output reservation. Peak price conservative upper bound US$0.48 using max rate $1.2/M tokens; estimate actual peak/off-peak costs separately from returned usage. No billing-account query or claim of measured invoice cost.

## Output and metrics

Both arms receive identical defect-review task and JSON findings schema. Fenced JSON is accepted; other malformed reports stay failed, no repair request. Model report, structured predictions, events, per-request HTTP/usage/time and config are preserved. No raw request headers or key values.

Manual review uses README contract and fixed oracle, without adding post-hoc defects. Every finding gets issue_correct and explanation_correct; line check is deterministic against the frozen exact line. If a line range is arguably relevant but not the exact labeled line, count it wrong under the strict metric and describe that limitation. Each repository has at most one known issue, so duplicate findings beyond the best matching one are false positives. Clean controls have no known issue within the stated input domain; out-of-domain/style suggestions are not counted as defects.

- Defect localization success: semantic issue recognized AND exact path/line / 18 defective repos.
- Issue detection recall: semantically correct known issue / 18, regardless of line.
- Evidence line accuracy: exact path/line / semantically detected issues.
- Clean-repository false positive rate: clean repos with >=1 finding / 6 (failed/malformed output separately reported).
- Finding false discovery rate: unmatched findings / all findings; report counts, not just rates.
- Completion and parse rate over all 24, failures not silently excluded.
- Mean end-to-end latency per arm over all attempted cases, mean tools and model requests, input/cache/output tokens, peak/off-peak estimated cost.
- Explanation correctness separately prevents a correct location with inaccurate reasoning from being treated as entirely correct.

Metrics have regression tests with hand-checkable examples. No hypothesis significance or generalization claims from this small correlated set. Public reports must show both arms and disclose ties/negative results.

## Scope and release

Deliver dataset, validator, runner, scorer, oracle tests, immutable result artifacts, manually reviewed metrics, README/report, credential/history audit and current HANDOFF. Public release only after scanning tracked files AND every reachable historical blob, checking .env exclusion and synthetic-only data, and verifying remote commit parity. Never save the runtime API key. No shell/write/retry tool is added to Agent.

Pricing reference checked 2026-12-01: https://api-docs.deepseek.com/quick_start/pricing/ . Actual API model field may remain alias; provider weights/version cannot be independently pinned.
