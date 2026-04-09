"""Runtime tuning aligned with RUNTIME_CONTRACTS (CaptchaChallenge confidence)."""

# LLM / planner: pause when below this threshold (contract: ~0.65 starting point).
CONFIDENCE_PAUSE_THRESHOLD = 0.65

# Worker idle poll when no queued runs (seconds).
WORKER_IDLE_POLL_S = 0.5

# SSE poll interval for live event tail (seconds).
SSE_POLL_INTERVAL_S = 0.4

# Max one browser action per observe-plan-act cycle (RUNTIME_CONTRACTS ApplicationAction invariants).
ACTIONS_PER_CYCLE = 1
