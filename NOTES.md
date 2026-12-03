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
