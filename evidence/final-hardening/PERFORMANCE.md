# Controlled workload verification

Apple M4, 16 GiB, macOS 27.0.1 arm64, Docker 29.5.3, Compose 5.1.4. Other builds and tests shared the host. These observations characterize two separate controls. No customer application, remote endpoint or owner database took part.

## HTTP receiver

The [engine verifier](../../backend/scripts/verify_http_scale.py) ran in a one-off Compose app container with the repository scripts mounted read-only. Its separate two-byte loopback receiver shared the same cgroup. Confirmed 2 CPUs, 1 GiB memory and read-only root, 256 PID ceiling and 64 MiB tmpfs. Python 3.12.16 and HTTPX 0.29.0. This exercises engine transport without management HTTP overhead, TLS or WAN traffic.

Run once in a fresh disposable project with built images and no existing report files. The verifier permits a confirmed synthetic workload only. The management service itself is not the receiver.

```sh
docker compose run --rm --no-deps -T -v "$PWD/backend/scripts:/app/scripts:ro" app \
  python -m scripts.verify_http_scale --requests 1000000 --workers 10 --timeout 5 --output /data
```

| Measurement | Result |
|---|---|
| [Measured calls](http-1000000.json) | 1,000,000 requested, started, completed and successful HTTP 200. Zero failures, cancellations or timeouts, 0% errors |
| Workload | Ten workers, no warm-ups, pacing or retries. Five-second request timeout, 3,600-second overall limit |
| Measured duration and goodput | 347.706 seconds, 2,875.996 successful calls/s |
| Approximate p50 / p90 / p95 / p99 | 2.764 / 5.638 / 7.294 / 12.449 ms |
| [Resource and receipt evidence](resources-1000000.json) | 343.039 CPU seconds (98.64% of one core), 102,576,128 peak client RSS bytes. Receiver 23.584 CPU seconds, 101,486,592 peak RSS bytes |
| Storage and cleanup | 62,211 report bytes combined. tmpfs empty before and after. Ten receiver connections, zero live afterward, zero worker tasks and slot released |

The [earlier host run](../day-17/HTTP.md) reached 3,716.808/s and p95 3.794 ms. This busier, container-limited run was slower. Different scheduling, resource limits and operating systems prevent attribution to an individual change. Receipt equality held. No throughput equivalence claim.

## PostgreSQL

[Scale checkpoint](../../backend/tests/test_sandbox.py), PostgreSQL 17.12, synthetic integer primary key, uniform seed 42, 500 COPY batches of 2,000. A dedicated Compose test worker ran as 10001 with 2 CPUs, 1 GiB, read-only root, no capabilities, no privilege escalation and a 64 MiB temporary mount. This uses the test image for pytest, separate from the packaged browser lifecycle. Sandbox PostgreSQL had 1 CPU and 768 MiB.

The worker reported 3.575 seconds. Start through join including commit took 3.620475 seconds. Independent count and distinct keys both returned 1,000,000. PostgreSQL size was 68,515,507 bytes. Available storage moved from 445,325,660,160 to 445,181,075,456 bytes on a shared disk. Budget and reserve each 2 GiB. Sampled docker stats maxima during the check were 98.69% CPU and 85.99 MiB for the worker and 54.88% and 95.56 MiB for the sandbox across the recorded interval. Sampling is not a continuous peak. The control sentinel survived, dataset cleared and sandbox deletion completed.

The [historical single-column control](../../docs/SYNTHETIC_DATA.md) took 1.776791 seconds. Host contention and storage conditions differ. A separate full opt-in run initially passed 476 tests and rejected two wider million-row trials at the 2 GiB default. This was an operator setup error. [The prescribed 4 GiB test setting](../../docs/TESTING.md) passed both without lowering safeguards. Defaults remain unchanged.

## Other measured controls

- Packaged CLI checkpoint against a separate capped 0.5 CPU, 128 MiB HTTP fixture completed 100 calls at concurrency 1 and 1,000 confirmed calls at concurrency 10. The latter took 4.579 s at 218.405/s with p95 51.862 ms and no errors.
- HTTP policy replay returned exits 0, 5 and 0 for healthy, intentionally regressed and corrected responses (0%, 100%, 0% errors). Equivalent five-order SQL checks returned 0, 5 and 0 at 2, 6 and 2 queries respectively. The independent required gate passed.
- [Commerce acceptance](../../frontend/tests/commerce.acceptance.ts) verified TLS, plan inspection, paired experiment rollback and scale budgets. Three execution samples per arm yielded median pairs in milliseconds of 0.024/0.003 at 1,000 synthetic rows, 0.241/0.008 at 10,000 and 3.032/0.010 at 100,000. The smallest gap is below the significance threshold. These are synthetic SELECTs. The original schema, indexes, rows and sequence digest matched before and after. No owner database was used.
