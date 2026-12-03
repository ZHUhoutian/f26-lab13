# Lab 13 notes

## Milestone 1: scan triage

1. `PATH_TRAVERSAL_IN` at `Receipts.java:46` (`read`, via `ServiceMain.java:171/174`): **real**. `fileName` is the raw request path after `/api/receipts/` (`getPath()` decodes `%2F` to `/`), passed unchecked to `Paths.get(dir, fileName)`, so anyone who can reach the service can read files outside `receipts/` with `..%2F`.
2. `PATH_TRAVERSAL_IN` at `Receipts.java:40` (`write`): **false positive**. Its only caller (`ServiceMain.java:155`) passes `result.requestId()`, which `WalkupService.newRequestId()` generates as `"wr-"` + 8 hex characters of a random UUID; no request field reaches the file name, and `dir` comes from the operator's `RECEIPT_DIR` env var.
3. `PREDICTABLE_RANDOM` at `TrafficRunner.java:53`: **false positive**. The `Random` only shuffles names and picks rooms and durations for a dev load generator (`mvn exec:java`, not the jar's main class); nothing secret or security-relevant comes from it, and the real request ids use `UUID.randomUUID()` (backed by `SecureRandom`).
