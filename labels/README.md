# Labels

Ground truth for injected faults and attacks.

**Detectors never read this folder.** The gateway, twin, CUSUM, classifiers and trust score must not open
anything here. Labels are joined with detector output only at evaluation time, in `experiments/`.
