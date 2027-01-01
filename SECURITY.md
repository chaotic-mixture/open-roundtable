# Security and privacy

Open Roundtable is a research prototype. Use synthetic or non-sensitive test data. The kernel runs locally. The optional peer examples start network services. The release exercises loopback communication on one machine. Deploying on other machines requires a separate review of transport, operators, access and data handling.

## Current defaults

The v0.0.10 command `python -m examples.phase3_review` works offline. It recomputes published measurements and never resumes inference. The evidence advice identifies missing fields without granting permission to share them. Use only synthetic observations with the [Yi codecs](docs/YI-002-2027-01-01.md). Their checksums detect accidental damage. They provide no sender authentication, confidentiality or replay protection for a deployed network. The local receiver scripts contact loopback only with an explicit `--run-local` option. Keep their databases private. The distributed local tables retain reservation times at minute precision and measured durations separately.

The [prospective review study](docs/REVOTE_PROTOCOL.md) uses the same six fixed routes and explicit paid authorization as the source study. The local expert calculates both cards once for each approved public case. A split first voter receives only one card. Each review sees both cards and the other valid voters' anonymous choices and priorities. This projection is a control on synthetic test inputs. It does not implement access control for confidential data. Keep journals and generated reports outside the public source inventory.

Use `python -m examples.phase3_report` for [offline verification](docs/V0.0.9.md#reproduce-offline). It reads only the public study inputs and does not open a connection. With `--out` it creates a new directory including a replay database. Keep all generated reports local. Reports made separately from private journals can contain accepted arguments. Never publish an entire working directory.

The six-seat relay example uses an inert hostname. The original HTTPS host remains pinned and the live study requires local credentials. A public service label gives no assurance about routing, model identity, independence or final billing. See the [API guide](docs/API_TEST_GUIDE.md#fixed-six-member-comparison) before considering a new run.

The [source comparison](docs/EVIDENCE_PROTOCOL.md) shares the mixed-panel transport and the same explicit paid override. Its separate format probe also uses paid routes. The new study allows only registered fictional reports and five closed ballot fields. A peer receives only an anonymous choice and a priority. This can still reveal a preference on a small panel. A directory or price lookup can repeat once after a transport failure. Model calls cannot. The numerical diagnostics use only pinned local models. The [citation replay](examples/evidence_citations.py) accepts three public examples and creates a new local ledger. Its checks assume an owner-controlled registry and cannot establish real-world source authenticity or permission to disclose other data.

The [mixed-panel study](docs/CIVIC_PROTOCOL.md) prints its design by default. Only its explicit paid flag enables the four fixed transit relay slots and direct off-peak Flash, overriding relay disabled/free-only settings for that run. It uses a fixed public brief, a synthetic survey when applicable, the voter's own accepted ballot and, in one branch only, other accepted first ballots. Arguments are untrusted text. The runner has no tools for a model to execute. Provider labels, hidden reasoning, billing and retention at the gateway are outside the local trust boundary. It can request another anonymous price lookup after a network failure. It never repeats a journaled inference. Use private, owner-controlled directories for live journals and resumption. The full local viewer includes model arguments. Only the normalized CSV omits these arguments by design. The separate format diagnostic contacts loopback Ollama only.

The separate transit pilot requires `python -m examples.transit_debate reports/new-run --authorize-paid-relays-and-direct`. This explicitly enables paid inference for one fictional debate, overriding disabled and free-only relay flags for this command. Six fixed model and key-slot pairs use the configured dashboard host after a directory check. Official Flash routes retain price checks. The pilot shares anonymous free-text model arguments across providers. Treat them as untrusted. Use local Ollama with cloud forwarding disabled. There is no automatic key rotation or retry. Token limits are requests and do not guarantee a billing cap.

The [structured discussion example](docs/API_TEST_GUIDE.md) separately permits direct BigModel and paid DeepSeek calls with explicit flags. Only fixed synthetic content and anonymous closed choices leave the machine. Keep the configuration outside the repository. The discussion has no failover or relay inference.

The data management CLI assumes a single owner with trusted filesystem access per directory. Configure OS account permissions, encrypted storage and backups for customer deployments. SQLite files are plaintext. Database policies govern this CLI; other processes with filesystem access can read or copy the files. Only the public catalog has a feed command. Sealed maintenance runs without a network request. Local model mode trusts the operator's loopback Ollama installation and its configuration; use locally installed weights and disable cloud forwarding there. API mode explicitly authorizes the configured service to receive the selected private record. Private summaries stay in the private database. Operators should use trusted URLs for public imports.

The optional model consultation sends the submitted schedule and candidate plans or audit findings to local Ollama on loopback port 11434 by default. Its evidence can contain the full request and reply. The priority review and synthetic voting examples run without a model.

The separate [CR-01B research runner](docs/CR01B_PROTOCOL.md) can send a fixed set of synthetic requests and public service descriptions to the official BigModel endpoint only with `--live bigmodel`. Only this route reads the local API configuration for inference. The standalone configuration check also reads it, with an anonymous price lookup only when explicitly requested. Keep the TOML outside the checkout. Never commit it or print credentials and response bodies. The transport does not support arbitrary user prompts, shifts, private records, relay inference, paid models or automatic retry. An unverifiable price or missing receipt stops the run. The local and offline paths require no provider credentials.

The [relay checks](docs/API_TEST_GUIDE.md#read-only-checks-for-relay-services) separate local settings inspection from two optional anonymous requests to OpenRouter's public catalog. They never contact a configured relay address or submit a prompt. CR-01C uses local inference only. The ignored reports directory can contain model receipts and SQLite journals. Share only the normalized exports.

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
