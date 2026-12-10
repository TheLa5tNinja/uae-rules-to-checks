# 3-minute walkthrough video: script

Record your screen with your voice over it (for example with Loom, or the Windows Snipping Tool's screen
recorder). Upload it and link it at the top of the README.

| Time | Show | Say (in your own words) |
|---|---|---|
| 0:00–0:20 | README top | "Abu Dhabi is turning regulations into rules AI can check, starting with food imports. This is my independent version of that pattern, built on the OpenAI API, with governance and security from day one." |
| 0:20–0:50 | Review screen, a clean case | "Every rule is checked and cites its clause and evidence. Simple rules are plain code; only rules that need interpretation go to the model. The officer always makes the final decision." |
| 0:50–1:20 | A case with an Arabic health certificate | "UAE documents arrive in Arabic and English, so the evals include Arabic certificates and labels, reported separately." |
| 1:20–1:50 | A case with a security flag | "Documents are untrusted. Here an applicant hid an instruction to approve the application. The scanner flags it and the case can only go to an officer. Every eval run includes cases like this, and a single approved one fails the build. I also test 44 attacks the scanner was never written for: it misses them, which is why it is only one layer, and none gets a non-compliant application approved." |
| 1:50–2:20 | Eval report and model comparison | "The headline metric is false approvals, which must be zero. I compare models on safety, accuracy, Arabic, cost and speed, including an open-weight model on my own hardware, because UAE customers care where data is processed." |
| 2:20–2:50 | DEPLOYMENT.md | "A demo is not a deployment. This is how I would take it live: shadow mode, then officer-assisted, then fast-track, each with exit criteria, KPIs and stop conditions." |
| 2:50–3:00 | Audit verify command | "And every recommendation and decision goes into a tamper-evident audit log." |
