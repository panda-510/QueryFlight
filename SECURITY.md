# Security and responsible disclosure

Use only on trusted, single-user development machines. Read the [security model and recovery guide](docs/SECURITY.md) before connecting anything. Keep management ports on loopback. Isolate real HTTP side effects independently of SQL experiments. Never use production targets.

Do not file vulnerabilities in public issues or PRs. If enabled, use **Security → Report a vulnerability** in this repository. Otherwise request a private channel directly from the maintainer before disclosing details. A dedicated disclosure address and response SLA have not been announced.

Share only a revision, impact, affected boundary and minimal synthetic reproduction privately. Remove secrets, tokens, hostnames and customer data. If exposed, stop the workload, revoke access and rotate affected secrets at their issuer. Preserve sanitized evidence. No published version is promised ongoing security support.
