# Security and privacy

Open Roundtable is a research prototype. Use synthetic or non-sensitive test data. The kernel runs locally. The optional peer examples start network services. The release exercises loopback communication on one machine. Deploying on other machines requires a separate review of transport, operators, access and data handling.

## Current defaults

The data management CLI assumes a single owner with trusted filesystem access per directory. Configure OS account permissions, encrypted storage and backups for customer deployments. SQLite files are plaintext. Database policies govern this CLI; other processes with filesystem access can read or copy the files. Only the public catalog has a feed command. Sealed maintenance runs without a network request. Local model mode trusts the operator's loopback Ollama installation and its configuration; use locally installed weights and disable cloud forwarding there. API mode explicitly authorizes the configured service to receive the selected private record. Private summaries stay in the private database. Operators should use trusted URLs for public imports.

The optional model consultation sends the submitted schedule and candidate plans or audit findings to local Ollama on loopback port 11434 by default. Its evidence can contain the full request and reply. The priority review and synthetic voting examples run without a model.

The peer examples separate a published directory listing from permission to submit a job or read statements. Use the mutual TLS settings with explicitly trusted identities for the certificate trials. The private-marker audit covers the recorded application traffic that it inspects. It does not monitor every process or network packet.

The Phase 3 tools trust the owner of a local SQLite file. Names and seat types are declarations. Several seats may belong to one operator. Advisory snapshots contain version references and vote counts, which may reveal individual positions in small groups. Sharing a ledger also exposes its underlying proposals and messages. Keep all ledgers and verification output outside the public release.

- The offline kernel needs no API key. Owner-selected API maintenance can incur the provider's charges.
- No automatic source-code changes and no self-improvement daemon.
- A passed vote is a procedural result, not proof of truth or permission to execute.
- Runtime databases and private reference conversations are excluded from Git and public packaging.

## Future integration requirements

Document the trust boundary of each adapter, resource ownership/authorization, actual cost, prompt-injection handling, message provenance and execution permissions. Anonymous participation does not imply permission to read local files or consume unlimited resources. Permission controls should be tied to concrete operations; they must not silently replace the open collaboration goal with a mandatory private-club architecture.

## Publication

Do not publish references/private, reports containing local paths, runtime state, .env files, model credentials, or copied conversations. Use an explicit allowlist and review a clean snapshot. .gitignore alone is not a privacy audit. No external security-contact email is configured yet; do not publish a vulnerability or credential in a public issue.
