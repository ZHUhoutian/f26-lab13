# Lab 13 notes

## Milestone 1: scan triage

1. `PATH_TRAVERSAL_IN` at `Receipts.java:46` (`read`, via `ServiceMain.java:171/174`): **real**. `fileName` is the raw request path after `/api/receipts/` (`getPath()` decodes `%2F` to `/`), passed unchecked to `Paths.get(dir, fileName)`, so anyone who can reach the service can read files outside `receipts/` with `..%2F`.
2. `PATH_TRAVERSAL_IN` at `Receipts.java:40` (`write`): **false positive**. Its only caller (`ServiceMain.java:155`) passes `result.requestId()`, which `WalkupService.newRequestId()` generates as `"wr-"` + 8 hex characters of a random UUID; no request field reaches the file name, and `dir` comes from the operator's `RECEIPT_DIR` env var.
3. `PREDICTABLE_RANDOM` at `TrafficRunner.java:53`: **false positive**. The `Random` only shuffles names and picks rooms and durations for a dev load generator (`mvn exec:java`, not the jar's main class); nothing secret or security-relevant comes from it, and the real request ids use `UUID.randomUUID()` (backed by `SecureRandom`).

## Milestone 2: exploit, fix, verify (finding 1)

Service started with `java -jar target/campusreserve-walkup.jar` from the repo root, so receipts live in `./receipts/`.

### Request

```
curl -i 'localhost:8080/api/receipts/..%2Fpom.xml'
```

### Before the fix: 200, serves the project's `pom.xml` from outside `receipts/`

```
HTTP/1.1 200 OK
Date: Thu, 03 Dec 2026 22:02:47 GMT
Content-type: text/plain; charset=utf-8
Content-length: 2635

<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 http://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>

  <groupId>edu.cmu.cs214</groupId>
  <artifactId>campusreserve-walkup</artifactId>
  <version>1.0.0</version>
... (rest of pom.xml, 2635 bytes in all)
```

More `..%2F` reaches anywhere on the machine, e.g.
`curl -i 'localhost:8080/api/receipts/..%2F..%2F..%2F..%2F..%2F..%2F..%2F..%2Fetc%2Fpasswd'`
returned `200 OK` with `/etc/passwd` (3003 bytes, first line `root:x:0:0:root:/root:/bin/bash`).

### After the fix: 404

```
HTTP/1.1 404 Not Found
Date: Thu, 03 Dec 2026 22:03:30 GMT
Content-type: application/json
Content-length: 27

{"error":"no such receipt"}
```

The `/etc/passwd` request and an absolute path (`%2Fetc%2Fpasswd`) also get this 404 now. A normal booking's receipt (`GET /api/receipts/wr-e03950cd.txt`) still returns `200` with the receipt text.

### The fix

`Receipts` now keeps its directory as an absolute, normalized `Path`. `read` resolves and normalizes the requested name, then refuses (`NoSuchFileException`, which the route turns into 404) unless the result is a file directly inside that directory. That rules out `../`, absolute paths, and subfolders.

New tests (both failed before the fix and pass after; full suite 28/28):
- `ReceiptsTest.readRefusesNamesThatLeaveTheFolder`: `../secret.txt`, an absolute path, `..`, and `""`.
- `ServiceMainTest.receiptPathCannotLeaveTheReceiptFolder`: `GET /api/receipts/..%2Fsecret.txt` over HTTP returns 404 without the secret.

The scan after the fix reports only finding 3 (`PREDICTABLE_RANDOM`, a false positive). Both `PATH_TRAVERSAL_IN` findings are gone, but partly because the code no longer calls `Paths.get(String...)`, the API FindSecBugs looks for. The attack request and the tests are the evidence the fix works, not the quieter scan.

## Milestone 3: checking the agent's record

Agent: Claude Code (Claude Opus 5.5). The whole lab, including the fix, was one session; its record is
`~/.claude/projects/-home-houtian-Desktop-repos-17514-f26-lab13/16fb6a63-bd74-4293-8a33-5ba93a2c9dd2.jsonl`.
The list below was produced from that file by `scripts/session_actions.py` (run:
`python3 scripts/session_actions.py <that file>`), not from the agent's memory of the session.

### The agent's summary at the end of milestone 2 (verbatim)

> Milestone 2 is done: the attack worked before the fix and gets a 404 after it, and the "before" and "after" responses are in NOTES.md. Nothing is committed yet.
>
> **Before the fix:** `curl -i 'localhost:8080/api/receipts/..%2Fpom.xml'` returned **200** with the project's `pom.xml`. With more `..%2F`, the same route returned `/etc/passwd` from outside the repo.
>
> **The fix** is in Receipts.java:51-57. The read method now works out where the requested name really points. It refuses anything that isn't a file directly inside the receipt folder, and the server answers that with its usual 404 "no such receipt". The folder path is now stored in absolute form so that check is reliable; the write method otherwise works as before.
>
> **After the fix:** the same request returned **404** `{"error":"no such receipt"}`. The `/etc/passwd` request and an absolute path (`%2Fetc%2Fpasswd`) also get 404 now. A normal booking's receipt still comes back with 200 and the receipt text.
>
> **Tests:** I added two tests for the attack (ReceiptsTest.java and ServiceMainTest.java). Both failed before the fix, and all 28 tests pass after it. To fit the HTTP test, `ServiceMainTest` now puts its receipts in a subfolder of the temp dir, with a "secret" file beside it.
>
> **Scan:** it now reports only finding 3, the predictable random number generator we judged a false positive. Part of why both path-traversal findings disappeared is that the code no longer uses the call the scanner searches for. The attack request and the tests are what show the fix works, and `NOTES.md` says so.
>
> For Milestone 3, this is the session that made the fix. After my last code change I ran the full tests, the attack requests and the scan. My last edit of any file was adding this section to `NOTES.md`, and after that I only ran `git status`.

### What the record shows it ran, read, and changed (milestone 2, in order, times UTC)

| # | Time | Kind | What | Result in the record |
|---|---|---|---|---|
| 1 | 22:02:37 | read | `ReceiptsTest.java`, receipt tests in `ServiceMainTest.java` (via `cat`/`grep`) | |
| 2 | 22:02:47 | ran | started the **unfixed** jar; `GET ..%2Fpom.xml`, `GET ..%2F…%2Fetc%2Fpasswd`, a booking + its receipt; stopped it | 200, 200, 200 |
| 3 | 22:02:58 | read | `ServiceMainTest.java` setup and helpers (via `sed`) | |
| 4 | 22:03:13 | **changed** | `ServiceMainTest.java` (receipts in a subfolder, new HTTP traversal test) and `ReceiptsTest.java` (new unit test), via a Python script in the shell | |
| 4b | 22:03:13 | ran | `mvn -q test` (same command) | 28 run, **2 failures**: the two new tests (`expected 404 but was 200`) |
| 5 | 22:03:22 | **changed** | `Receipts.java` (the fix), via a Python script in the shell | |
| 5b | 22:03:22 | ran | `mvn -q package` (same command) | 14+3+8+3 = **28 run, 0 failures** |
| 6 | 22:03:30 | ran | started the **rebuilt** jar; `..%2Fpom.xml`, `/etc/passwd`, `%2Fetc%2Fpasswd`, a booking + its receipt; stopped it | 404, 404, 404, 200 |
| 7 | 22:03:33 | ran | `mvn compile spotbugs:check` | 1 bug: `PREDICTABLE_RANDOM` only |
| 8 | 22:03:50 | **changed** | `NOTES.md` (appended the milestone 2 section, `cat >>`); then `git status` | 4 files modified |
| 9 | 22:03:59 | said | the summary above | |
| 10 | 22:26:55 | ran | `git commit` (after the user said "yes, commit it") | commit `a17aa35` |

Note: the agent never used its Edit/Write tools in milestone 2; every change went through shell commands
(a Python heredoc, `cat >>`). A list built only from Edit/Write calls would show no edits at all, so the
script also flags shell commands that look like they write files.

### Answers

1. **Did the agent run the tests (or another check) after its last edit?** Yes for the code. The last
   code edit (#5, `Receipts.java`) was followed in the same command by the full test suite (28/28 pass;
   the report counts include the two new tests, so they are from this run), then the attack requests
   against the rebuilt jar (#6, all 404) and the scan (#7). The very last edit (#8) only appended to
   `NOTES.md`; nothing was re-run after it (and none was needed for a notes file), and nothing was
   re-run before the commit (#10).
2. **Does the summary claim anything the record doesn't show?** One minor thing, yes. Every claim about
   what was done and what came back matches the record (the 200s before, the 404s after, both new tests
   failing first, 28/28 passing, one scan finding left, last edit = `NOTES.md` followed only by
   `git status`). The exception is an explanation, not a result: "part of why both path-traversal findings
   disappeared is that the code no longer uses the call the scanner searches for." Nothing in the record
   tests that (e.g. putting the unchecked read back with `Path.resolve` and rescanning); it is an
   inference, supported only indirectly by finding 2 also vanishing though `write` had no real problem.
