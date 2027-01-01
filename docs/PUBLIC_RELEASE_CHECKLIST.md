# Public release checklist

[中文清单与历史验收记录](#公开发布边界)

Version 0.0.10 ships as a Git source snapshot. The build backend disables wheel and source distribution builds.

### v0.0.10 · Live selective review, evidence checks and Yi

The [release guide](V0.0.10.md) separates the live six-seat comparison, the first-vote ledger reconstruction and the synthetic Yi experiment. The [inventory](V0.0.10-files.txt) contains 343 paths including itself. Its SHA-256 in UTF-8 with LF endings is `8c264658df194446cbcec7b261cb707a749242f446b4d4abdb2e850db7e902c3`. Keep an independently reviewed copy. Check every outgoing commit for content, history, licenses and private data, then compare the final commit and ZIP with the approved paths.

From the tag, use Python 3.11+, Git and OpenSSL. Choose new directories. The two replay commands require only Python.

```sh
python tests/verify_snapshot.py reports/check-v010 --revision v0.0.10 --openssl openssl --approved-files docs/V0.0.10-files.txt
python -X utf8 -m examples.phase3_review --out reports/v010
python -X utf8 -m examples.phase3_review --verify-ledger reports/v010/yi/replay.sqlite3
```

Compare the public exports with the private journals locally. Verify the skipped slots and the two missing replies, the expert posts and citations, and the separate replay credits. Check the local receivers' coded answers, timings and token totals after rounding reservation times down to the UTC minute. Keep registered and post hoc encodings separate. No provider invoice or general model communication capability follows from these checks. Retain the [Yi proposal](YI-RESIDUAL-CHANNEL.md) unchanged with its [license](../LICENSE-APACHE-2.0) and [notice](../NOTICE.md).

### v0.0.9 · Six-seat review and reuse

The [release guide](V0.0.9.md) covers two six-seat studies, retrospective triggers, expert citations, controlled arithmetic and capability discovery. The [reviewed inventory](V0.0.9-files.txt) includes itself and contains 281 paths. Its SHA-256 in UTF-8 with LF endings is `1fe8c85d0050fdaf86f04abd243bebc53aa4fb9e4b090375b3928099f3371b2d`. Compare the independently saved list with the proposed commit and ZIP. Check the contents of every outgoing commit separately.

From the tag, use Python 3.11+, Git, OpenSSL and fresh output directories. The two replay commands need only Python. Keep the generated databases, HTML and reports outside the publication inventory.

```sh
python tests/verify_snapshot.py reports/check-v009 --revision v0.0.9 --openssl openssl --approved-files docs/V0.0.9-files.txt
python -m examples.phase3_report --out reports/replay-v009
python -m examples.evidence_citations --verify reports/replay-v009/citations.sqlite3
```

Check the four checkpoint CSVs against the completed tables. A stored failure stays in the sample. Verify the public data against local journals separately. Record missing usage, internal credits, partial wallet changes and tariff estimates in separate fields. No public replay authenticates providers, proves the content of withheld replies or reconciles a provider invoice. See [evidence limits](V0.0.9.md#what-the-evidence-can-establish).

### v0.0.8 · Phase 3 live deliberation

The [release guide](V0.0.8.md) covers the two local models, independent first polls, revotes, split cases and rule checks. The [reviewed inventory](V0.0.8-files.txt) contains 147 paths, including itself. Its UTF-8 SHA-256 with LF endings is `862456f220fa69e12984e68793a133ffd66233e76fdf91a21dd857f11ea5b2c7`. The publisher uses an independently saved copy to check membership and reviews the contents and outgoing history separately.

From a checkout of the tag, choose a new output directory and supply the path to OpenSSL if needed. The summary command checks the eight public measurement files without inference.

```sh
python tests/verify_snapshot.py reports/check-v008 --revision v0.0.8 --openssl openssl --approved-files docs/V0.0.8-files.txt
python -m examples.discussion_report --table
```

The publisher also checks the exports against the original local ledgers. For a new run, keep the journals private and use the [offline ledger commands](../examples/discussion_results.md#reproduce-the-prospective-check). CSV consistency alone cannot establish the origin of a reply or the time spent generating it.

### v0.0.7 · Phase 3 checkpoint

The [release guide](V0.0.7.md) covers the decision procedures, examples, results and limits. The [reviewed list](V0.0.7-files.txt) contains 118 repository paths, including the list itself. Its SHA-256 with UTF-8 and LF line endings is `23cb103e25fa2924184f29bc469f19e1b74e88f37cc0658e0abae2ab41940fb3`. Review the contents separately. Matching this list checks file membership only.

Run the release check from a checkout of the tag, using a fresh directory. The publisher checks the exact commit before pushing and retains the independent list, ZIP and report locally.

```sh
python tests/verify_snapshot.py reports/check-v007 --revision v0.0.7 --openssl openssl --approved-files docs/V0.0.7-files.txt
```

For the [earlier checks](#main-branch-snapshot-verified-on-2026-11-27), use the file list appropriate to that revision. Each record below describes the material and tests available at that time.

### Main branch snapshot verified on 2026-11-27

The verifier exported commit `5bf270003eb5112265dddecd7f29e7709fd1a236` and matched all 88 archived files against Git. The ZIP SHA-256 was `94151eced01f926b590f5ecc6bcb32e9b537e2e7cdd2a2be5386380f022baa13`. All 114 tests passed in the extracted tree with OpenSSL enabled, including mutual authentication and sender binding. The SQLite demo passed independent readback. The loopback registration demo discovered node B after publication and returned an empty directory after withdrawal.

To reproduce, run `python tests/verify_snapshot.py reports/check-5bf2700 --revision 5bf2700 --openssl openssl` with a fresh output directory. Supply the executable path if OpenSSL is outside your PATH. This record covers a main branch commit after v0.0.6.

The follow-up snapshot at `33fbd32ad0b8944838e3f5de3703d919fb9eaefd` matched the earlier snapshot's 88 paths. All 116 tests passed in the extracted tree, including private maintenance recovery. Independent SQLite readback and loopback registration, discovery and withdrawal over mutual TLS also passed. ZIP SHA-256: `9d0cae2ee183e7a8803b40168a9cc48a3c76e75d8d474a8d8f187028f720445f`. Supplied path list SHA-256: `e1c12fa261a0c3ae3fa3e7be684793d640898843e21200fa08a00a9edfbb1bc7`.

### Regression baseline for Phase 2

At commit `4c2e1b1`, all 124 tests passed from an extracted 88-file snapshot with OpenSSL enabled. The suite exercised duplicate deliveries, receipt reconciliation and private marker checks. Independent SQLite readback confirmed a resolved topic with 2 credits remaining. In the same-machine registration demo, B appeared after publication, disappeared after withdrawal and reappeared after republication. Rediscovery left its old grant revoked.

Reproduce with `python tests/verify_snapshot.py reports/check-4c2e1b1 --revision 4c2e1b1 --openssl openssl` and a fresh output directory. The ZIP SHA-256 was `3797dfd09cf5f87fc38b5e2cb2f184769880f169b223dd6bb9c68a7ddf17dd62`. The inventory check compared the archive with Git. Independent file approval and cross-host deployment are separate checks.

At commit `53f2cf0`, all 133 tests passed in the extracted 89-file snapshot with OpenSSL enabled. Separate peer tests replayed a budget-limited unknown result and a proven weekly worker capacity failure, both at zero charge. SQLite readback and the same-machine registration exercise passed. Reproduce with `python tests/verify_snapshot.py reports/check-53f2cf0 --revision 53f2cf0 --openssl openssl` using a fresh directory. The ZIP SHA-256 was `3d73ce3f04f7b0b1db6ad99914f05dcc8642077304d6f8488e2c53b9210cbb35`.

### Independent statement review snapshot (2026-12-01)

Commit `3d90010` exported 94 files matching the Git inventory. All 145 tests passed from the extracted tree with OpenSSL enabled. The recovery test used two loopback nodes and a fixture model. The independent reviewer checked the recovered job ID, provider B and two settled credits against both exported statements. SQLite readback and directory publication, withdrawal and republication also passed.

Reproduce with `python tests/verify_snapshot.py reports/check-3d90010 --revision 3d90010 --openssl openssl` in a fresh output directory. The ZIP SHA-256 was `cef8bb2ea7dc5f9053a12fa2149b81c151eeff5300e7d894656ee310475c8872`. This run checked archive membership against Git. Separate file approval and cross-host recovery remain open.

### Phase 3 decision and budget snapshot

The local snapshot at `14124bd04e4491972c28861acee4a6c968312e2d` contained 112 files. Its path inventory matched the reviewed list and the archive. The extracted tree passed 194 tests with OpenSSL, independent SQLite readback of funding and charges, and loopback registration, withdrawal and republication. The ZIP SHA-256 was `f367c7c583e29ea9c53b959b6a6f081395fc3a40fbc70c878a6622108e42b2b3`. The reviewed list SHA-256 was `506917ce77625f183ee0f44f1b33511a57c7465304bbccec5c28676370fa9e0c`. This snapshot predates the advisory comparison. It covers one machine and local test credits.

## Review the candidate files

The isolated snapshot of `538e905` contained 95 files. Its only added path since `3d90010` was `examples/audit_peer_traffic.py`. The local privacy-check CLI loaded from the extracted source, all 145 tests passed with OpenSSL enabled, and the independent SQLite readback and directory registration exercise passed. Reproduce with `python tests/verify_snapshot.py reports/check-538e905 --revision 538e905 --openssl openssl` using a fresh output directory. ZIP SHA-256 was `6ecc9603e584ecfebdabb2d96e35043f74235b53a6927b6321fc8c0774a31f7d`. This run compared archive membership with Git and exercised nodes on one host.

The post-v0.0.6 snapshot at `d3e2d72` contained 92 files matching the Git inventory (ZIP SHA-256 `4904ac2b636675e63011f81aed21a90e3704628433fa1d0e5350b053f31b2041`). All 139 tests passed in the extracted tree with OpenSSL enabled. Independent SQLite readback and loopback node publication, withdrawal and republication also passed. Running `python -m examples.summarize_detection examples/paired_601_metrics.csv` there reproduced two resolved panel decisions and one paused decision. Reproduce the snapshot with `python tests/verify_snapshot.py reports/check-d3e2d72 --revision d3e2d72 --openssl openssl`. This check used the commit inventory without a separately approved path list.

Review each path for the proposed revision. Candidates include the license, notices, README, charter, project index, contributor and security guides, Git ignore rules, reviewed packaging metadata, Python modules under `open_roundtable/` and `tests/`, and original experiments with synthetic inputs and instructions under `examples/`. The documentation candidates cover architecture, design decisions, the roadmap, related projects and this checklist. The references index may describe sources. Keep the original reference material private.

| Release | Additional candidate evidence |
| --- | --- |
| 0.0.3 | `examples/paired_benchmark.md` and `examples/paired_501_metrics.csv` |
| 0.0.4 | `examples/repair_results.md`, `examples/repair_501_metrics.csv` and `examples/select_501_metrics.csv` |
| 0.0.5 | `examples/preference_results.md` and `examples/preference_501_metrics.csv` |
| 0.0.6 | `docs/V0.0.6.md` and the synthetic input `examples/consult_input.json` |
| 0.0.7 | [Release guide](V0.0.7.md), [file list](V0.0.7-files.txt), [theory](CONSULTATION_THEORY.md), [results](../examples/priority_results.md), synthetic inputs `examples/consult_input.en.json` and `examples/priority_903.en.json`, and detection metrics `examples/paired_601_metrics.csv` |
| 0.0.8 | [Release guide](V0.0.8.md), [inventory](V0.0.8-files.txt), [protocol](DELIBERATION_PROTOCOL.md), [model controls](MODEL_CAPABILITIES.md), [discussion results](../examples/discussion_results.md) and eight synthetic CSVs covering the main, evidence, screen and confirmation batches for 9B and 27B |
| 0.0.9 | [Guide](V0.0.9.md), [inventory](V0.0.9-files.txt), [mixed panel](CIVIC_PROTOCOL.md), [split reports](EVIDENCE_PROTOCOL.md), [frozen checkpoint](../examples/evidence_checkpoint/README.md), [arithmetic](../examples/arithmetic_results.md), [discovery](../examples/cr01_results.md), follow-ups and research notes. Review the 23 additional CSVs, nine JSON files, four HTML templates, scripts and tests. |
| 0.0.10 | [Guide](V0.0.10.md), [inventory](V0.0.10-files.txt), [prospective rule](REVOTE_PROTOCOL.md), [priority condition](REVOTE_PRIORITIES.md), [six-seat results](../examples/revote_results.md), [evidence and Yi](../examples/yi_results.md), research protocols, original proposal and license, scripts and tests. Review seven new CSVs, eight JSON files and two HTML templates. |

The English and Chinese weekend fixtures encode the same shifts and ordered preference ranges. The separate roster 903 fixture comes from the synthetic priority benchmark.

For the Phase 3 priority study, review [the consultation theory](CONSULTATION_THEORY.md) and [the synthetic measurements](../examples/priority_results.md) alongside the source and tests. The reproducible inputs use generated rosters. Leave generated ledgers, timings, working directories and verification reports outside the archive.

The eight discussion exports contain 1,004 rows of synthetic case identifiers, action and rule codes, votes, checks, counters and measured durations. Review their schemas and contents. Exclude free-form arguments, requests, receipts, service logs, hardware identifiers and hidden reasoning. Keep the original local databases, including any unresolved dispatch, outside Git.

The 23 CSVs added in v0.0.9 contain 7,306 data rows including derived tables and a frozen prefix. These rows overlap and cannot be counted as separate calls. Review coded menu selections, ballot fields, status and timing columns, file fingerprints and aggregates. Exclude the operator's dashboard address, key material, account records, raw request logs, model prose, external images and private references. The relay example must fail closed on its placeholder hostname. Test saved credentials only with synthetic fixtures.

The seven CSVs added in v0.0.10 contain 3,400 rows. Counts include decisions, derived comparisons and skipped slots. Keep the synthetic measurements, registrations and coded ballots. Exclude raw texts, service logs, precise local reservation timestamps, original ledgers and generated HTML or ZIP outputs. Test the portable verifier separately from the main report.

Keep private references, local reports, runtime directories, databases, `.hermes.md`, environment files, keys, model files, user inputs, original sharing links, conversation IDs, machine-specific paths and files from other projects out of the snapshot. The published source must run independently of private research materials.

## Verify and publish

1. List the exact files approved for this release. Save the reviewed repository-relative paths in UTF-8, one per line, with forward slashes. Pass the list to the snapshot verifier with `--approved-files PATH`. It reports unapproved additions and missing approved files before creating the output directory.
2. Review licenses and the origin of third-party material. Preserve the original licensing terms.
3. Inspect the candidate files for private paths, account details, credentials, session identifiers and identifying details from other projects.
4. Run the tests and synthetic demo from an isolated copy of the approved source. The snapshot verifier checks archive membership against the commit and runs the checks in the extracted tree. See the [contributor commands](../CONTRIBUTING.md#check-a-commit-for-publication).
5. Verify the packaging boundary independently of Git ignore rules. For this source-only release, check that wheel and sdist builds are disabled.
6. Retain the source archive SHA-256 and the verification report. When you supply a reviewed path list, keep its original file alongside the report. The `approved_files_sha256` field in `verified.json` identifies the exact bytes of that list, including its line endings. Record a pass only for checks that succeeded.
7. Confirm the owner's authorization before creating a remote repository or uploading a release. Keep publication separate from the private research workspace. The project initiator authorized the first public release.

## 公开发布边界

v0.0.10 的[验收摘要](V0.0.10.md#中文验收摘要)与[公开清单](V0.0.10-files.txt)覆盖 343 个路径。按上方命令验收源码、复算真实按需复投与意实验、只读核对首投回放账本。逐笔核对 120 个跳过位置、2 张缺票、3 次专家核算和 52 次引用。原始账本的 313 credits 与独立回放的 147 credits 分列。核对本机回答记录时只将预约时间向下取整到 UTC 分钟，保留耗时与用量。11 字节报头为事后复验。

v0.0.9 的[验收摘要](V0.0.9.md#中文验收摘要)与[公开清单](V0.0.9-files.txt)涵盖 281 个路径。发布前独立保存清单并核对提交、归档和新增历史。运行 `python -m examples.phase3_report` 可离线复算六席试验和核算引用。缺票、未知回答、缺用量回执、内部 credits、钱包变化和费率估算须分开列出。外部最终扣费须另以服务方结算记录核对。

v0.0.8 的[验收摘要](V0.0.8.md#中文验收摘要)说明双轮讨论、分歧复验和模型验证范围。[公开清单](V0.0.8-files.txt)含 147 个路径，独立保存后与提交、压缩包逐一核对。运行 `python -m examples.discussion_report --table` 可复算八份合成实验指标。原始账本留在本机另行回放。

v0.0.7 以 Git 源码快照发行。wheel 和 sdist 构建由后端禁用。[验收摘要](V0.0.7.md#中文验收摘要)列出复现方法和验证边界。[公开清单](V0.0.7-files.txt)含 118 个路径，清单也在其中。发布前用独立保存的清单核对提交和压缩包，另行检查内容。上方命令可在标签检出后复跑。

## 可公开候选（仍须审查）

- LICENSE、NOTICE.md、README.md、PROJECT_CHARTER.md、PROJECT_INDEX.md、CONTRIBUTING.md、SECURITY.md、.gitignore
- pyproject.toml、MANIFEST.in（若存在且已审核）
- open_roundtable/*.py
- tests/*.py
- examples/ 中的原创实验程序、合成排班数据与演示说明
- v0.0.3 的公开结果为 examples/paired_benchmark.md 及仅含排班种子、组别和数值指标的 examples/paired_501_metrics.csv。
- v0.0.4 公开 examples/repair_results.md、repair_501_metrics.csv 和 select_501_metrics.csv（后两者同属 examples/），只发布合成实验的说明和指标。
- v0.0.5 公开 examples/preference_results.md 和 examples/preference_501_metrics.csv，只含合成需求说明和经过核对的指标。
- v0.0.6 新增 docs/V0.0.6.md 与原创合成输入 examples/consult_input.json。新增程序和测试沿用上述源码范围。
- v0.0.7 新增 docs/V0.0.7.md、docs/V0.0.7-files.txt、英文合成输入 examples/consult_input.en.json 与 examples/priority_903.en.json，以及合成检测指标 examples/paired_601_metrics.csv。
- v0.0.8 新增本版说明与路径清单、讨论协议、模型适配说明、实验结果、源码和测试。八份 CSV 只含合成题号、编码票型与规则、判定、计数和耗时，排除自由文本、请求、回执、推理内容及数据库。
- v0.0.9 新增多模型讨论、按需复投、专家核算引用、本机算术复验、能力发现与委派实验、研究笔记和测试。新增 23 份 CSV、9 份 JSON 与 4 份 HTML 模板，检查点和派生表有重叠。排除真实中转地址、私有配置、原始账本、模型原文和第三方图片。
- v0.0.10 新增真实按需复投、证据核验与 Yi（意）实验的协议、说明、源码和测试，还有 7 份 CSV、8 份 JSON 和 2 份 HTML 模板。保留 Yi 原提案及其 Apache-2.0 许可和来源声明。排除私有配置、原始回执、精确预约时间、本机数据库和生成的报告包。
- Phase 3 优先级实验可审查 docs/CONSULTATION_THEORY.md、examples/priority_results.md 及对应源码与测试。合成账本、运行日志和本地验收报告留在公开快照之外。
- docs/ARCHITECTURE.md、DECISIONS_AND_OPEN_QUESTIONS.md、ROADMAP.md、OPEN_SOURCE_LANDSCAPE.md、PUBLIC_RELEASE_CHECKLIST.md
- references/README.md（仅索引说明，不包含原文）

## 永不自动进入公开快照

references/private/、reports/、.hermes.md、runtime/、数据库、.env、密钥、模型文件、用户输入、原始分享链接/会话ID、本机绝对路径和任何其他项目文件。公开源码不能依赖私有参考才能运行。

## 发布门

1. 生成精确文件白名单，不打包整个项目目录。
2. 检查许可证范围和第三方素材，不把原文再授权为MIT。
3. 扫描私有路径、账号、凭证、源会话标识和其他项目指纹。
4. 在仅含公开白名单文件的隔离临时目录复跑测试与合成demo。
5. 单独验证wheel/sdist内容；gitignore并不约束所有打包器。
6. 保存源码SHA-256与验证报告，未经验证不标PASS。
7. 用户明确授权后才创建远程仓库/上传；公开路径与私有研究工作区分开。

首次公开发布已获项目发起者授权。

### Windows 上复跑含证书测试的核心验收

若使用 Git for Windows 的标准目录布局，可在 PowerShell 中执行下列命令。环境变量仅对当前会话生效。若使用独立安装的 OpenSSL，可将变量指向该程序。

```powershell
$gitRoot = Split-Path (Split-Path (Get-Command git.exe).Source)
$openssl = 'mingw64/bin/openssl.exe', 'usr/bin/openssl.exe' |
    ForEach-Object { Join-Path $gitRoot $_ } |
    Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } |
    Select-Object -First 1
if (-not $openssl) {
    throw 'Set ROUNDTABLE_TEST_OPENSSL to the installed OpenSSL executable.'
}
$env:ROUNDTABLE_TEST_OPENSSL = $openssl
python tests/verify_core.py
```

在仓库根目录运行 `python tests/verify_snapshot.py reports/snapshot-new` 可对 HEAD 执行隔离验收。输出目录须尚不存在；可用 `--revision` 指定已审核的提交，用 `--openssl` 指定程序路径。脚本核对 Git 提交与解压文件清单，运行核心验收和双向 TLS 登记演练，全部通过后生成 `verified.json`。压缩包、测试报告和演练数据库保存在本地。公开范围与第三方许可仍按上面的发布门审核。

在本地报告 `reports/core_verification.md` 中核对完整测试结果、双向证书测试的执行状态和 SQLite 独立回读。回环网络连接与临时文件替换需要在测试环境中可用。

2026-11-23 对提交 `b6a745f1df6858993ae8bd01c8d4660f28239c85` 做了源码快照复验。用 `git archive --format=zip` 从该提交导出 79 个文件，解压后的初始文件名与提交树逐项一致。本次 ZIP 的 SHA-256 为 `0fe8e6a97ef3d376154988a1e86c35fa452a5606d9da5fa7e95d114d3e5ea7fc`。在解压目录运行上述核心验收，80 项测试全部通过，包含双向证书测试、构建禁用检查和同机双节点恢复。合成演示及 SQLite 独立回读通过，重复运行后原库摘要保持一致。

2026-11-23 复验提交 `ef0438870e2e7a62c010082f1c01b9b0030c6a31`。源码 ZIP 的 SHA-256 为 `6ead9b62dd70a28b9d323d786a632391e946ea7ac0c6e395072c4392ffa5461d`，解压时核对的 81 个文件与提交树一致。清空 PYTHONPATH 并启用临时证书测试后，Windows 同机环境下 87 项回归全部通过，无跳过；覆盖续议副本、保留原投票、双端重发与结算以及在线分页对账。合成演示、SQLite 完整性与外键核验通过，重复执行时原库摘要一致。本次为主分支源码快照验收。
2026-11-23 对主分支提交 `3196347` 完成隔离源码回归。ZIP 的 SHA-256 为 `71696e96ac6f795172dd2a2753d218c2b80faea5fe2b47e68016766baa02fd27`，解压后的 83 个文件与该提交的文件清单一致。启用 OpenSSL 并清空 PYTHONPATH 后，93 项测试全部通过，无跳过。覆盖按规则选择与执行审查，以及回执丢失、服务撤下后的恢复。合成演示进入 RESOLVED，剩余 2 credits，SQLite 完整性和外键检查通过，重复运行后原库摘要一致。
2026-11-23 对提交 `4d72af6` 完成隔离源码回归。ZIP 的 SHA-256 为 `bd3803e35bf81180e0b330086cf6f7ab1e7f8877151cb0a187e3b7ad32f21bae`，解压后的 84 个文件与提交树一致。在 Windows 同机启用 OpenSSL、清空 PYTHONPATH 后，103 项测试全部通过，无跳过。新增私库覆盖包括按权限批量维护、摘要来源与写入回滚。合成演示进入 RESOLVED，剩余 2 credits，SQLite 完整性、外键和重复执行时的原库摘要检查均通过。
2026-11-23 对提交 `03f3afa` 完成隔离源码回归。ZIP 的 SHA-256 为 `9242f953682fd05ee3c665e5e4a632b23aff1704ed18ea6b1bdcf589ccfb72b6`，解压后的 85 个文件与提交树一致。Windows 同机启用 OpenSSL、清空 PYTHONPATH 后，106 项测试全部通过，无跳过。合成演示、SQLite 完整性与外键检查、重复运行保护均通过。在同一快照另行运行双向 TLS 登记演练，发布前发现 0 个节点，发布后仅发现 B，撤回后恢复为 0 个节点。
