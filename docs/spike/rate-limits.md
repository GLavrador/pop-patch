# Rate limits without a key

Measured on 2026-12-09 11:29 UTC from a home connection. Each stage ran 180 s with no retries, 60 s apart, and the ramp stops once more than 5% of calls get HTTP 429. Review calls ask for a different game-day every time, so the 10-minute response cache does not inflate the numbers.

| Endpoint | Target req/s | Achieved req/s | Calls | OK | 429 | Other errors |
|---|---|---|---|---|---|---|
| GetAppReviews | 0.5 | 0.50 | 91 | 91 | 0 | 0 |
| GetAppReviews | 1.0 | 0.99 | 178 | 178 | 0 | 0 |
| GetAppReviews | 2.0 | 1.99 | 358 | 358 | 0 | 0 |
| GetNewsForApp | 0.5 | 0.50 | 91 | 91 | 0 | 0 |
| GetNewsForApp | 1.0 | 1.00 | 181 | 181 | 0 | 0 |
| GetNewsForApp | 2.0 | 1.98 | 357 | 357 | 0 | 0 |

## Verdict

- GetAppReviews: 2.0 req/s without throttling.
- GetNewsForApp: 2.0 req/s without throttling.

Three-minute stages cannot rule out hourly or daily quotas, so the pipeline keeps 1 req/s (at most 86,400 calls a day, under the 100,000 in the terms) and the client still backs off on any 429.
