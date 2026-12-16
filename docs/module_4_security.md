# Module 4 Security & Threat Model

- **SSRF Prevention:** Custom REST and webhook URLs block `localhost`, `127.0.0.1`, `::1`, private IPv4/IPv6 ranges (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`, `169.254.0.0/16`), and cloud metadata endpoints.
- **Credential Vault:** Secrets are never returned in API responses or logs; masked hints (`***abcd`) are shown instead.
- **Deterministic Permission Engine:** LLMs never self-approve; `SENSITIVE_OPERATION` and `EXTERNAL_SIDE_EFFECT` actions require human approval bound to exact `params_hash`.
- **Database Safety:** Read-only parameterized queries by default; destructive SQL (`DROP`, `DELETE`, `ALTER`, `TRUNCATE`) is blocked.
- **Unknown Outcome Guard:** Network/timeout failures after dispatch transition to `UNKNOWN_OUTCOME` and are not blindly retried.
