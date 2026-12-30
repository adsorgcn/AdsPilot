# 变更记录

规则：主.次.末。日常改动只动末位；「迭代小版本」动中间位；大版本第一位由老板决定。三处一致：VERSION、本文件最上面一条、git tag。本文件记细节，README 的「进度记录」记叙事，每版两处都写。

## 2.3.0（2026-12-30）谷歌 Ads API 权限判定环：只判不替做

developer token 落日后，Google Ads API 的级别随 Google Cloud 项目走，Basic 以品牌验证为前提，品牌验证看账号对首页顶级私有域的所有权，三道门（同意屏与品牌提交、桌面 OAuth 客户端、Apply for access）谷歌只留了控制台。这版不替用户走这三道门，只判三样、给一张带值的清单；冻结内核 `core/judge/judge.py` 的 `WEIGHTS`、`TH`、`f_v5` 与 `ADJUST_ORDER_*` 逐字不变，已有 39 个接口的契约不动。

一，新脚本 `plugins/traffic/google-ads/access_check.py`（只用标准库）三个子命令：`site` 判用户产品站够不够品牌验证（https、公网域、自有域而非 ai.studio / run.app / workers.dev / github.io 等共享子域、首页可达且不跳域、无登录墙、title 与 description、正文够不够说清产品、应用名与首页一致、隐私政策链接且同域且有实质内容且提到 Google、条款、联系方式、无占位符），同时输出 facts（含站内高频词 `site_terms`）、11 步带值的控制台 `checklist` 与申请表答案 `slots`；`answers` 判 Agent 按 slots 写的答案（槽位齐全、网址同域、描述 60 到 250 词且含应用名或域名与至少两个站内词、与内置模板句四元词组重合率不超过 0.25 且无空话、邮箱域、能力含 Keyword Planning、系列类型含 Search、Yes/No 字面、无令牌形态），两个用户的答案因此不会一样；`tier` 用用户自有凭据打一次只读探针（1 次账号查询加 1 次 KeywordPlanIdeaService 最小请求）分级 `basic_or_above` / `explorer` / `test` / `credentials` / `unknown`。不带 `--apply` 时 `site` 只判 `--html` 给的本地页、`tier` 只回计划；对谷歌控制台、表单、Search Console、Cloudflare 零写零提交。

二，接口与注册：`traffic/google-ads` manifest 加 `access_check` 动作（插件版本 2.3.0），统一接口 `traffic.google-ads.access_check`（第 40 个）带请求与响应 schema 与离线样例；`interface_runner.py` 对 kind 为 `tier`、或 `site` 无 `html` 的请求在未 apply 时返回 dry_run 计划，apply 时追加 `--apply`；`schemas/interfaces.json` 与 `docs/接口盘点.md` 重生成。

三，工程书与技能：`BOOK.md` 新增 `M0_GOOGLE_ACCESS`（进入条件、判站、写并判答案、交清单由用户自己点、等谷歌与被拒重判、换 token 与探针验级、Ads API 项目不挂账单与免费试用的红线）与两条 RULE、一条 RUBRIC（S9）、两条 FALLBACK；技能新增触发词「开谷歌API」（只走本环），`skills/sem.md`、`.dsh/skills/sem/SKILL.md`、`integrations/dsh/SKILL.md`、`integrations/dsh/index.mjs` 与 Node 测试同步；`plugins/traffic/google-ads/使用方法.md` 加「权限判定」一节。

自测与真实世界：`access_check.py --selftest`（可注册域、合格站、共享子域、登录墙、无隐私链接、清单与槽位、模板句与具体描述、探针分级）、`tests/run.sh` 全量、`adspilot.py --selftest` 40/40、`validate.py --all` 与 `--interfaces`、Node 测试与严格 iLang 语法检查全部通过。Basic 与 Explorer 内嵌申请表的字段官方未公布，所有者账号里没有 Explorer 级项目可看，答案槽位按 Standard 外链表单的 11 题反推，多出来的题由 Agent 按同一规则现答。

## 2.2.4（2026-12-28）engines.dsh 去掉上限，DeepSeek Harness 0.3.0 起可装

插件声明的宿主范围从 `>=0.2.1-rc.5 <0.3.0` 改为 `>=0.2.1-rc.5`。DeepSeek Harness 0.3.0 起的版本（含 0.4.0-rc.1）此前被兼容性检查拒装，宿主按 includePrerelease 判范围，去掉上限后预发布版也能装。冻结内核、脚本、工程书正文与技能都逐字不变，只有版本号跟着走。

## 2.2.3（2026-11-22）修复已上传转化归零与佣金报表缺失或过期误触发止损

修复转化上传回执后的次轮表现归零缺陷与佣金报表缺失或过期时的止损误判风险；冻结内核 `core/judge/judge.py` 的 `WEIGHTS`、`TH` 与 `f_v5` 结构逐字不变。

一，已上传＝不重传，但仍计入同一窗口的表现：`core/ledger/reconcile.py` 保持 `rows` 与 `chargebacks` 仅输出 `uploaded_at IS NULL` 的待上传事件（避免 `conversion.upload`、`convert_export.py` 与 `convert_api.py` 重复回传），同时新增按 `event_id` 去重的 `window_rows`、`window_chargebacks`、`pulled_at`、`commissions_window` 以及 `ledger_conversions(con)`（包含已标 `uploaded_at` 的窗口内与账本历史已对账转化，并在 `redacted()` 中同步脱敏 `gclid`）。`core/loop/daily.py` 的 `step_judgments` 与 `build_report` 改为按 `window_rows` 合并账本历史转化（按 `config.fx` 折成账户币种）汇总系列与关键词表现及本轮报告摘要，消除「一笔转化上传成功后下一轮被当成零转化」导致的误停投与误降预算。

二，报表缺失或过期＝表现未知，不按零转化暂停或降预算，硬性支出上限照常：`core/loop/daily.py` 在 `step_commissions` 对非零 API 失败直接返回缺失，并新增 `commissions_freshness` 对照当前投放报表日期核验佣金报表是否存在、是否带有效时间戳、是否过期或窗口残缺。表现未知时，`campaign.adjust` 与 `keyword.action` 的 `conversions` / `commission` 置为 `None`（`performance_known: false`）；`core/judge/judge.py`（`local_choice`、`local_vector`、`_within_caps` 及外部提供者 `aut` 上限）与 `soul/default.soul.md`（保持 `ADJUST_ORDER_DOC` / `ADJUST_ORDER_CODE` 同序守卫）跳过 `stop_loss_no_conversion`、`commission_below_roi_floor` 与 `clicks_without_conversion` 并在跨越止损门槛但表现未知时禁止盲目 `budget_up`，同时保留硬性支出上限（`stop_loss.test_spend_total` / `caps.stop_loss_spend`）与出价上限（`avg_cpc > bid_cap`）照常自动执行。若线上此前已开启自动执行，建议人工复核升级前依赖转化的停投与降预算动作。

自测与真实世界：`reconcile.py --selftest`（验证 `mark_uploaded` 后 `rows` 不重传且 `window_rows` 保留已上传转化）、`judge.py --selftest`（新增 `T9-a`）与 `daily.py --selftest`（新增 `T9-a` 上传后表现保留与 30 天累计转化防误停、`T9-b` 报表缺失、`T9-c` 报表过期与窄窗）以及全量 `tests/run.sh`、7 天离线模拟验收、16 项 Node 测试与严格 iLang 语法检查全部通过；没有碰真实账号。

## 2.2.2（2026-11-20）npm 包检索元数据优化与 ilang.ai 官方链接对齐

面向 npm 注册表与搜索引擎优化 `adspilot` 组合包展示与检索，并统一补齐 `https://ilang.ai` 与 `https://dsh.ilang.guide` 站点入口；投放、账本与冻结判断层一行未动。

- `package.json`：`homepage` 与 `author.url` 设为 `https://ilang.ai`（`repository` 与新增 `bugs` 指向 GitHub 仓库），更新中英双语 `description`，扩充 34 个涵盖 `ilang`、`mcp-server`、`ai-agent`、`deepseek-harness`、`sem`、`ppc`、`google-ads`、`affiliate-marketing`、`cj-affiliate`、`impact` 与中文核心词的 `keywords`。
- `README.md` 与 `README.en.md`：首屏补充 H1 标题关键词与 `ilang.ai`、`dsh.ilang.guide`、GitHub、npm 导航栏，正文与页脚补齐 `ilang.ai` 上下文链接，快速上手加入 `npm install adspilot`，并将跨语言 README 链接改为完整 HTTPS 地址以消除在 npmjs.com 页面上的相对路径失效。
- `BOOK.md`、`skills/sem.md`、`.dsh/skills/sem/SKILL.md` 与 `integrations/dsh/SKILL.md`：同步版本号 `2.2.2` 与 `homepage: https://ilang.ai`。
- 自测与真实世界：`tests/run.sh`、严格 iLang 语法检查与 16 项 Node 测试全过；没有碰真实账号。

## 2.2.1（2026-11-20）统一外部写双开关门控与调度器默认预览

收口日循环、统一 JSON 接口、MCP 与随附调度模板的外部写门控，彻底取消「仅设置 `config.apply: true` 或仅传 `--apply` 即可写外部」的单边放行；冻结内核 `core/judge/judge.py` 的 `WEIGHTS`、`TH`、`f_v5`、`ADJUST_ORDER_*` 与 `local_choice` 逐字不变。

一，集中式 fail-closed 写门控：新增 `core/selfcheck/write_gate.py`（`resolve_write_mode`、`WriteGateError`），供 `core/loop/daily.py`（`Run`、`run_once`、`main`）与 `core/agent/interface_runner.py`（`config_for`）共用。未请求 `apply` 或显式传 `--dry-run` / `"dry_run": true` 时一律解析为只读预览（即使本机 `config/adspilot.json` 中 `"apply": true`）；请求 `--apply` / `"apply": true` 时必须同时满足本机配置 `"apply"` 为字面布尔 `true` 且无 `dry_run`，否则在调用外部脚本前拒绝返回（缺配置、`config.apply` 缺失或为 `false`、非布尔字符串/数字类型、以及 `--apply` 与 `--dry-run` 冲突均不作类型强转，直接拦截）。`adspilot.py` 新增 `--dry-run` 选项并禁止覆盖请求体内非布尔或冲突的 `apply` / `dry_run` 字段。

二，下游预览隔离与 `--ack` 加固：预览模式下 `daily.py` 照常产出本地报告与运行日志、执行已配置的只读拉取，但绝不调用外部写插件、绝不生成可执行的 `runs/<id>/actions-todo.json` 或 `data/outbox/conversions-*.csv`、绝不把可变动作标成 `applied: true`，也不写入可被回填的 `todo` 动作备注；`runs.summary` 记录运行模式（`preview` / `apply`），`daily.py --ack` 与接口 `loop.ack` 对预览轮次或缺失 `actions-todo.json` 的轮次一律确认 `0` 项。既有判断模式（`M3..M8`、`propose_only`）、用户决定、预算上限与异常暂停闸门在双开关开启时照常生效。独立工具脚本（如 `core/launch/launch.py`、`plugins/*/*.py`、`core/selfcheck/preflight.py`）维持原有命令行 `--apply` 单参数约定不变。

三，随附调度器默认显式预览与文档对齐：`core/loop/crontab.example`、`core/loop/systemd/adspilot-daily.service` 以及 `core/loop/windows/{register-task,run-task}.ps1` 默认一律显式传 `--dry-run`（Windows 注入 `-DryRun` 并拒绝 `-Apply` 与 `-DryRun` 同用），不改动本机已安装任务；旧版仅靠 `config.apply: true` 跑实盘的无人值守调度升级后会停留在只读预览，须由所有者显式改为带 `--apply`（Windows 带 `-Apply`）的独立命令后才继续写入。同步对齐 `AGENTS.md`、`CLAUDE.md`、`.cursor/rules/adspilot.mdc`、`BOOK.md`、`skills/sem.md`、`.dsh/skills/sem/SKILL.md`、`core/loop/使用方法.md` 与 `core/agent/使用方法.md`。

自测与真实世界：新增 `tests/write_gate_selftest.py`（19 项真值表单元测试 + 118 项覆盖 `daily.py`、`adspilot.py` 与 `mcp_server.py` stdio 的隔离桩测试与调度模板检查）并接入 `tests/run.sh`，更新 `tests/k2_windows_preview.ps1`；无网络、无凭据环境下 `tests/run.sh`、7 天离线模拟与验收、严格 iLang 语法检查及 16 项 Node 测试全部通过（Linux 环境未装 `pwsh`，Windows 脚本完成静态检查）；没有新增真实账号实测。

## 2.2.0（2026-11-19）单线无人值守闭环、判断生态、开局总检与 DSH 3.1 工程书插件包

将 AdsPilot 从可调用的模块集推至可无人值守跑通单线投放与 DSH 3.1 原生接入的状态；冻结内核 `core/judge/judge.py` 的 `WEIGHTS`、`TH`、`f_v5`、`ADJUST_ORDER_*` 与 `local_choice` 逐字不变。

一，单线循环、账本与统一接口加固：`core/loop/daily.py` 加入 Data Manager 新建转化操作传播期 `retry_later` 自动延续、负额拒付（chargebacks）对账、每轮 `fx.json` 与去重状态落盘；`core/ledger/reconcile.py` 与 `core/ledger/subid.py` 增加 `schema_version=1`、已上传转化游标、事务一致性与 `/export` 拉取截断保护；`plugins/traffic/google-ads/{report_api,convert_api,convert_export}.py` 补全诊断、幂等与游标回传；`core/loop/sentinel.sh` 在已有本地日志告警之外新增可选 `ADSPILOT_NOTIFY_WEBHOOK` POST（只含轮次、状态、退出码与耗时，不含任何凭据或原始点击标识）；`core/judge/calibrate.py` 支持结合只读 SQLite 账本统计点击到转化的 P90 归因窗口并按当轮 `fx.json` 与去重快照输出阈值校准建议；`schemas/interfaces.json` 与 `core/agent/{interfaces,interface_runner,mcp_server}.py` 扩充至 39 个接口（15 项主干、24 项插件），MCP 服务支持单次调用参数绑定配置、7800 字符有效 JSON 裁剪及 exit 4 凭据诊断。

二，判断感知插件生态与 L2 评测：`core/judge/judge.py` 新增 `judgment.provider_chain` 顺序回退链（任一外部感知提供者缺环境变量、超时或响应无效时干净回退至 `local` 并在输出标 `fallback: true`）；新增 `core/judge/eval_provider.py`（注册接口 `judge.eval`）与 `tests/fixtures/judge-benchmark.json`，对齐正典 `reference/ilang/ilang_judge_validator.py` 自动化核验感知层 L2 五项门槛（`schema_rate >= 0.99`、`mode_acc >= 0.90`、`mae <= 0.12`、`boundary_acc >= 0.80`、`jcs >= 0.90`，外部提供者有回退不通过）；新增 `plugins/judgment/_template/` 供外部开发感知插件；`plugins/judgment/{llm,jev,soul-api}/provider.py` 对齐 `--soul` 与统一契约并补充本地测试；`core/agent/interface_checks.py` 新增自定义判断插件动态 `::BOUNDARY` 执行检查。

三，冷启动 OAuth 与上线前总检：新增 `plugins/traffic/google-ads/oauth_helper.py`，以桌面回环 + PKCE 一次性申请 `adwords` 与 `datamanager` 双作用域 refresh token（支持 `--no-browser` 与 `--manual`、仓库外 `0600` 文件输出及 `--check` 范围校验）；新增 `core/selfcheck/preflight.py`（注册接口 `selfcheck.preflight`），默认离线核查配置、`SOUL` 与 `fx`、判断提供者与环境变量，显式传 `--apply` 时只读探测 Google Ads 账户币种是否等于 `config.currency`、OAuth 双 scope 及 Cloudflare 落地位 `/health` 与 `/export` 鉴权。

四，DSH 3.1 同仓工程书插件包：在当前仓库内提供完整 DSH 插件形态（不另建仓库），根目录增加 `package.json`（npm 包名 `adspilot`，`dsh.bundle.patch` 指向 `./cordis.patch.yml`）、`cordis.patch.yml`（声明式挂入 `id: adspilot`）、`skills/sem.md` 与 `.dsh/skills/sem/SKILL.md`（触发词为 `SEM` 与 `付费投流`）、完整 `::ILANG::v5.0::ENGINEERING_BOOK` 工程书 `BOOK.md`（`M0_SETUP` 至 `M5_REPORT`、8 条 `::RUBRIC`、7 条 `::FALLBACK`）、`integrations/dsh/index.mjs`（导出 `adspilot` Cordis 插件、`sem` 技能与 `adspilot_book` 分页工具，内置 8000 字符分片、GitHub/Gitee 双源清单 `sha256_lf` 验签、1 小时缓存与离线包内副本回退）及 `integrations/dsh/plugin.test.mjs`（16 项 Node 测试）；同步更新 `integrations/dsh/SKILL.md`、`AGENTS.md`、`CLAUDE.md` 与 `.cursor/rules/adspilot.mdc` 的共享正文，对齐 DSH 3.1 凭据账本（`env/ledger.env` + `env/keys.env` / `grant`）流程。

自测与真实世界：全部离线自测（`tests/run.sh`、39/39 接口自测、`mcp_server.py --selftest`、`eval_provider.py --selftest`、`calibrate.py --selftest`、`oauth_helper.py --selftest`、`preflight.py --selftest`、`sentinel.sh` 临时本地回环告警演练、`node --test integrations/dsh/plugin.test.mjs` 16/16 项，以及钉版 iLang 校验器对 `CONTRIBUTING.md`、三份入口文件、`BOOK.md` 与 `.dsh/skills/sem/SKILL.md` 的严格检查）全过；没有新增真实广告或联盟账号实测。

## 2.1.4（2026-11-06）补齐 Windows 模板与路径回归测试版本记录

补齐 302291f 的测试改动记录。Windows 任务模板自测同时检查 PowerShell 退出码与完成标记，避免仅返回 0 的占位程序被误判为执行成功；失败时显示捕获的错误输出。补充默认同盘 runs 与 data/outbox 路径引用保持原格式的回归断言，并仅在该路径回归用例内忽略旧脚本的 ResourceWarning。该测试提交已通过 Linux、Windows 的 Python 3.9 与 3.12 CI；没有新增真实账号实测。

## 2.1.3（2026-11-06）开放插件贡献与跨平台检查

贡献文件列出各插件的契约、schema、自测和证据要求。新增 PR、问题模板与关键文件所有者。CI 配置覆盖 Linux、Windows 和两个 Python 版本，运行完整测试、接口及 schema 校验、密钥形态扫描。扫描覆盖 Git 已跟踪文件及 UTF-16 文本，命中时仅报告数量；跨磁盘的 Windows 运行目录使用可定位的相对引用。本地证据为自测。v2.1/interfaces 的每次推送会触发托管作业，逐项结果见该提交的 GitHub Actions 检查及本批 REPORT。

## 2.1.2（2026-11-06）DSH 宿主接入

DSH 技能、MCP 配置和三份入口说明如何把 AdsPilot 放在记忆仓库旁。handoff 工具只向 CURRENT.md 写一行运行摘要，同一轮可重复执行。证据为本地样例。 K3 使用方法列出十个 DSH stdio 配置字段和创造模式的一句话。已在离线的官方 DSH 客户端列出 36 个工具并调用本地判断。

## 2.1.1（2026-11-06）IP 情报与循环验收工具

ipintel 首发 ipapi.is，提供过滤用的 country、数据中心与代理标志。日循环支持按样例模拟连续七天，验收器检查运行记录，校准工具从报告和账本输出阈值提议。另附 Windows 每日任务与小时哨兵模板。注册表纳入模拟、验收、校准与 IP 查询四项能力，CLI 与 MCP 均可调用。CJ 与 Impact 的 offers 筛选参数按提供者区分。证据为样例和自测，真实七天须在学员环境完成。

## 2.1.0（2026-11-06）统一 JSON 接口与 MCP

`schemas/interfaces.json` 登记 9 项主干和 23 项插件动作；`docs/接口盘点.md` 对照原脚本参数及证据。CLI 和本地 MCP 共用同一份请求、响应和自测样例。对外执行要求调用者显式开启 apply，且本机配置同意。三份入口补充使用方法，严格检查使用钉版的 iLang 校验器。证据为离线自测。

## 2.0.21（2026-10-20）首发 Impact 联盟插件

第二家联盟。`plugins/affiliate/impact/`：照 `plugins/affiliate/契约.md` 的四个动作，把 impact.com 伙伴 API（v16）翻译成主干认的形状；只用标准库，凭据 `IMPACT_ACCOUNT_SID`、`IMPACT_AUTH_TOKEN` 只住环境变量，HTTP Basic。

offers：`GET /Campaigns?InsertionOrderStatus=Active` 只列已加入项目，只留 Type=Performance 且合同 Active 的；`GET /Contracts` 取佣金率（DefaultPayoutRate 或 DefaultPayout）、锁定期（Locking.Period）、cookie 窗口（ValidReferrals 里 CLICKS 的 Window 折成天）、币种、特别条款原文（`--with-terms`）；token 没勾 Contracts 作用域时回 403，合同字段填 null 并在 stderr 说明，不算失败。`HasStandDownPolicy` 为 true ⇒ `brand_bidding_allowed` false，政策文件说 true 也不放行；其余政策字段从 `data/inbox/impact-offer-policy.json`（按 CampaignId 键）读。**epc 一律 null**：Impact 伙伴 API 不给任何项目层面的 EPC 或转化率，不编数；选品第一条算不出来，开局第一轮只能用户 `--pick`，跑起来以后用 `partner_performance_by_program` 报表与自己的点击算。`offer_ref` 形如 `impact:<AdvertiserId>:<CampaignId>`，`click_url` 是项目的 TrackingLink。

link：追踪链接后追加 `subId1=<token>`（官方写法，vanity 链接也认），已有 subId1 不分大小写替换，其他参数保留；上限 255 位字母数字，主干 20 位 token 稳稳装下。

commissions：`GET /Actions` 按最后更新时间开窗（StartDate/EndDate 成对，跨度不超过 45 天，脚本切段并翻 `@nextpageuri`）；按更新时间而不是事件时间开窗，是为了让状态变化也落进窗口。PENDING ⇒ new、APPROVED ⇒ closed，`sub_id` 装 SubId1，`click_time` 装 ReferringDate。Impact 没有负数的新记录，撤销是同一笔 Action 的 State 变 REVERSED：只出一行拒付 `<Id>:rev`（amount 为负，is_chargeback true，original_event_id 指向原 Id），金额优先取同窗口 `GET /ActionUpdates?State=REVERSED` 的 DeltaPayout，没有就取 Payout 或 IntendedPayout 的相反数；不出正数的 REVERSED 行，否则对账会把它灌成正向调整。`offer_ref` 要 AdvertiserId，先 `GET /Campaigns` 建 CampaignId → AdvertiserId 表。日常循环只调 commissions 一个动作，所以拒付行随佣金一起出。csv 退路读后台 Action Listing 导出，表头别名还没对着真实导出核过。

chargebacks：从 commissions 输出筛 is_chargeback 行；Impact 的原事件 id 永远可知，unlinked 只会是缺 ActionId 的坏数据。

公用 `impact_common.py`：Basic 认证、分页（跟 `@nextpageuri`，没有就按 `@numpages` 加 Page）、429 按 Retry-After 退避一次、403 抛 Forbidden 让调用方降级、401 抛 Unauthorized 退出码 4；报错信息里的 AccountSID 抹成 `<SID>`。

主干两处：`core/launch/launch.py` 写 offer 表时参数名改为取联盟插件 manifest 的 `limits.sub_id_param`（原来写死 `sid`），提示文字里的政策文件按插件名拼；`core/lp/lp_check.py` 认「直投联盟链接」除了域名表，再按路径形状 `/c/数字/数字/数字` 认 Impact 的追踪链接（它的追踪域名按品牌各不相同，列不完），自测加一例。其余主干不动，f_v5 冻结区逐字不变。

样例：`tests/fixtures/impact.{campaigns,contracts,actions,action-updates}.json`（字段名照 v16 文档逐字）与标准形状的 `commissions.impact.json`；`tests/run.sh` 加四行；`plugins/README.md` 首发列与 README 骨架一行加 impact。

自测：四个脚本 `--selftest` 只读 fixtures 全过（offers 12 项检查、commissions 9 项含 csv 退路、link、chargebacks）；`lp_check`、`launch` 自测照过；`validate.py --all` 全过；`tests/run.sh` ALL OK（33 项）。

真实世界：2026-10-20 用老板的真凭据只读跑了一遍（全部 GET，没有写任何东西）：认证通，Campaigns、Actions、ActionUpdates、Reports 回 200，限速头 1000/500/250 与文档一致；账号零个已加入项目，`offers` 出 0 行并在 stderr 提示去 Marketplace 申请，`commissions --days 7` 与 `chargebacks --days 7` 各 0 行，StartDate/EndDate 的写法被接受；`link` 用样例 TrackingLink 装上 subId1。Contracts、Ads、Deals 回 403，是 token 作用域没勾（token 卡片里补 Contracts 读权限即可），插件按设计降级。输出与代码里 grep 不到 token 与 SID。有项目后的真实 Actions 行、Contracts 字段取值、csv 表头，三样还没核。

## 2.0.20（2026-10-19）Windows 上能跑

第一次在 Windows 11 上跑 `tests/run.sh`：`python3` 是微软商店的占位别名，二十九项全 FAIL；换成真 Python（3.13）后还剩七项。四个原因，全在环境与仓库的接缝上，投放逻辑一行没动，f_v5 冻结区逐字不变。

一，解释器。`tests/run.sh` 先试 `$PYTHON`（没设就是 `python3`），不能用就依次退到 `python`、`py`，开头打印用的是哪一个；每行 `run python3` 改成 `run "$PY"`。

二，CRLF。系统级 `core.autocrlf=true` 加 `.gitattributes` 的 `text=auto`，把钉版本的 `reference/ilang/ilang-latest.md` 检出成 CRLF，整文件 sha256 与 `.sha256` 对不上（提交的 blob 哈希是对的，CI 在 Linux 上一直绿）；`ilang_runtime.py verify` 与自检 `ilang_runtime` 失败，`daily.py --selftest` 因自检失败停在第一步。现在 `.gitattributes` 把 `ilang-latest.md`、`.sha256` 与所有 `*.sh` 钉成 `text eol=lf`；`verify` 与自检遇 sha 不符而文件里有 CRLF 时，按 LF 再核一次，核过算过，并提示重新检出可消除。

三，编码。GBK 控制台编不出「⇒」，`judge.py --selftest` 与 `spec.py --selftest` 打印用例名时 UnicodeEncodeError（其他文件里的「⇒」都在注释与文档字符串里，不打印）。`judge.py` 加 `console_safe()`：输出流不是 UTF-8 时改成 `errors=replace`，编不出的字符打成 `?`，不崩；`judge`、`spec`、`daily`、`launch` 的 `main` 开头各调一次。另一头加 `child_env()`：`daily.run_script`、`launch.run`、`judge.call_provider` 拉起子脚本时带 `PYTHONUTF8=1` 并按 UTF-8 读回（原来按系统编码），平台报表与联盟数据里出现 GBK 之外的字符（商标符、表情）时子脚本不再崩在打印上。`tests/run.sh` 也开 `PYTHONUTF8=1`。

四，时区。Windows 的 `zoneinfo` 没有系统时区库，`ZoneInfo("Asia/Tokyo")` 抛 ZoneInfoNotFoundError，`convert_export.tz_of` 原来静默退回 UTC；两个转化脚本的自测要 `+09:00`，失败。现在 `tz_of` 退回 UTC 时在 stderr 说一句（时间列仍带偏移，时刻不变，只是不按配置的时区显示；装 `tzdata` 即可）；自检加 `timezone`（快速模式第十二项，全部十四项），查不到 `config.timezone` 给 WARN 不给 FAIL，没有 config 查 example 里的；两个自测改用 `selftest_tz()`：有 zoneinfo 用 Asia/Tokyo，没有就用固定 +09:00 核同一条格式化路径，输出里写明。

另修一处陈旧：Google Ads 插件 `manifest.json` 的 `limits` 还写着 `max_cpc_default: 0.25` 与 `first_day_budget_default: 5`，这两个常数 2.0.15、2.0.16 已从 SOUL 拔掉，代码里没有地方读它们，删掉。

使用方法：`core/agent/使用方法.md` 自检一节加 Windows 一段；`core/loop/使用方法.md` 任务计划一句加 `python` 与 `PYTHONUTF8=1`。README 状态表的自检数改为十四项（快速模式十二项）。

自测：Windows 11、Python 3.13.15、GBK 管道、未装 tzdata、CRLF 检出的工作区上，先按 2.0.19 跑出七项失败，修后 `tests/run.sh` ALL OK（自检 `timezone` WARN，`ilang_runtime` 走 CRLF 退路）；重新检出为 LF 后 `verify` 不再走退路；同一机器装了 `tzdata` 的 venv 下 `PYTHON=<venv>/python tests/run.sh` ALL OK。既有用例一个没改。

真实世界：没有碰真实账号。

## 2.0.19（2026-09-27）补 2.0.18 的上限实测记录

只改文档，不动代码。2.0.18 那条写着「没核：改已有系列的每次点击上限要一条真系列才核得了」，09-26 当天老板点头后已经补核，这版把它写进仓库。

真实世界：2026-09-26 在真实账号上建一条日预算 1 港币、建好即暂停的尽可能多点击系列（只建预算与系列，不建广告组与广告），走日常循环同一条降价路（`deploy_api.py --actions`，系列动作带 `bid_cap`）：每次点击上限 4.56 港币改 4.00，读回 4.00；再跑一次同样的动作，nothing to change，幂等成立。测完系列连预算删净，账号里没有测试系列；账号原有的 banking 系列没碰。到此 2.0.18 的降价路在真实账号上全核过，还没核的只剩 `budget_api.py --campaigns`（仍是 0 行，要一条跑起来的系列）。记录写进 `plugins/traffic/google-ads/使用方法.md` 的「实测记录」与 STEP 2a。

自测：没有代码改动，`tests/run.sh` ALL OK，`selfcheck.py --quick` PASS，既有用例不变。

## 2.0.18（2026-09-26）出价方式默认尽可能多点击

老板 2026-09-26 定的。第二轮真实账号核验查明：谷歌对手动 CPC 不给推荐预算，换成尽可能多点击（TARGET_SPEND）就给。预算照谷歌推荐，所以默认出价方式改成尽可能多点击，系列的每次点击上限就是出价上限（min(offer 的 bid_cap, caps.max_cpc)，都没有用谷歌推荐出价），选品第一条的账不变。用户明确要手动出价就在 brief 写 `bidding: manual_cpc`，照旧，这时谷歌不给推荐预算，预算由用户定。

改动：traffic-spec schema 的 `bidding.strategy` 允许 `maximize_clicks`（默认）与 `manual_cpc`，样例 spec 改成默认。`spec.build` 读 `brief.bidding`：尽可能多点击时 `max_cpc` 是每次点击上限（用户写的，没写就是出价上限），广告组不写出价；不认的出价方式报问题。`deploy_api` 建系列时尽可能多点击发 `targetSpend.cpcBidCeilingMicros`，广告组与词不发出价。日常降价先查系列真实的出价方式：尽可能多点击把每次点击上限设成动作带的出价上限，已不高于它就不动（报表窗口是 7 天，改完几天里均价还会高于上限，设成同一个数不会一天天往下砍）；手动 CPC 照旧降广告组出价；别的出价方式跳过。尽可能多点击的系列上词的降价跳过并写明原因。`budget_api --new` 的出价方式跟要建的系列一致（默认 TARGET_SPEND）；谷歌会把请求里的当前预算也当一档返回，现在剔掉。判断：keyword.action 在系列是尽可能多点击时不看「高于出价上限 ⇒ 降价」这条（词级出价不生效，由系列的每次点击上限管）；默认 SOUL 2.4.0 加「出价方式」一节，改 campaign.adjust 与 keyword.action 各一条规则，顺序守卫照过，f_v5 冻结区逐字不变。开局：尽可能多点击时不再拿第一个过线词的出价当上限（这段拆成 `bid_defaults`），`data/inbox/campaigns.json` 记 `bidding`。日常循环：词与系列的状态带 `bidding`（老系列没写就是手动），系列降价的动作带 `bid_cap`。契约与使用方法同步：manual 路在后台出价选「点击次数」并设每次点击费用上限。

另修一处：`deploy_api --spec --validate-only` 原来逐步校验，给系列填的占位预算 `campaignBudgets/1` 不存在，谷歌在引用上就退回 RESOURCE_NOT_FOUND，出价等字段根本没校验到。现在整条系列（预算、系列、地理语言与否定词、广告组、关键词、广告）放进一个 `googleAds:mutate`，用临时 ID 互相引用，一批校验。

自测：T7-a 到 T7-i 先在 2.0.17 上跑出失败再修（默认仍是手动、预算请求仍是 MANUAL_CPC、当前预算混在几档里、尽可能多点击的系列仍按词降价、validate 模式在预算引用上退回；手动出价的对照组在 2.0.17 上本来就过），修后全过。T7-i 有一处断言写宽了，把跟踪模板里 ValueTrack 的花括号也当成没填的占位符，改成只查步骤占位符。既有判断用例、用户用例与日常循环样例的判断逐行不变。

真实世界：2026-09-26 在真实账号上只读加 validate-only 核过，没建也没改任何东西。默认请求下谷歌给新系列推荐预算 84.76 港币（几档 67.81、84.76、101.71，当前预算已剔掉），带不带 isNewCustomer 一样，写 manual_cpc 时照旧不给；spec 出 {maximize_clicks，每次点击上限 4.56 港币}；整条尽可能多点击的系列 validate-only 一批通过；降价要用的系列查询与词查询（带出价方式与每次点击上限字段）谷歌收下。没核的：改已有系列的每次点击上限要一条真系列才核得了；`--campaigns` 仍是 0 行，`parse_existing` 的取值还等有推荐时再核。

## 2.0.17（2026-09-26）谷歌推荐预算：按真实账号核出的三处改

CC 在真实账号上只读核了 2.0.15 与 2.0.16 没核过的接口，核出三处，照改：`budget_api.py --new` 只给国家代码会被拒（CAMPAIGN_BUDGET_RECOMMENDATION_TYPE_REQUIRES_EITHER_POSITIVE_OR_NEGATIVE_LOCATION_IDS_FOR_SEARCH_CHANNEL），现在按国家查地区常量填 `positiveLocationsIds`；`--campaigns` 的查询单选了 `campaign_budget_recommendation` 的子字段，v25 报 UNRECOGNIZED_FIELD，现在整个选，从对象里取推荐值（只有一档没标推荐时取那一档）；两个输出的 `currency` 原来取自 brief，现在查账户币种（谷歌返回的金额是账户币种）。开局与日常循环发现推荐预算的币种与 `config.currency` 不一致就不用，提示改配置。主流程拆成 `run_new`、`run_campaigns`，离线可测。

自测：T6-a 到 T6-d 先在 2.0.16 上跑出失败再修，修后全过；其余不变。

真实世界：CC 2026-09-26 核的结果：加上地区 ID 后建系列前的推荐能调通，那次谷歌没给推荐；已有系列的查询改成整个选后能过，0 行；报表的首页出价估计字段谷歌收下了，没退回，但账号近 7 天没有关键词数据，值没法核。本版改动后还要再核一轮。

## 2.0.16（2026-09-26）预算照谷歌推荐

老板 2026-09-26 定的：谷歌的推荐是权威，照做；用户要改自己改；拿不到推荐、又没法替用户判断的时候，交给用户定。主干不自己定预算常数，也不另加条件。

SOUL 删掉整段 `budget`（`first_day` 5、`daily_cap` 10、`step_pct` 20、`ramp_min_days` 3、`min_days_between_changes` 2），版本 2.3.0，正文加「预算」一节。`MONEY_FIELDS` 去掉预算两项。campaign.adjust 原来的「盈利、跑满 3 天、隔 2 天 ⇒ 加 20%，不超过 10 美元」换成：谷歌对这条系列推荐了新预算且与当前不同 ⇒ 按推荐改（高了 budget_up，低了 budget_down），用户设了 `caps.daily_budget` 就不超过它；没有推荐 ⇒ 预算不动。止损规则（测试总额、无转化、roi_floor）照旧排在前面。新增 `judge.budget_target`。campaign.launch 不再套首日预算常数，只有用户设了 `caps.first_day_budget` 才管。`spec.build`：预算 = brief.daily_budget（用户写的），没写用谷歌推荐 `brief.google_budget`（用户上限封顶），都没有 ⇒ 报「缺预算，请你定」，spec 建不了。开局没写预算时调新插件动作 `budget`（`plugins/traffic/google-ads/budget_api.py --new`，RecommendationService.GenerateRecommendations，CAMPAIGN_BUDGET，SEARCH，新账号带 isNewCustomer）；谷歌只给几档、没标推荐时列出几档请用户定。日常循环 api 路每轮跑 `budget_api.py --campaigns`（GAQL FROM recommendation，CAMPAIGN_BUDGET），manual 路读 Agent 从后台抄的 `data/inbox/budget-recommendations.json`；状态带 `google_budget` 与当前预算，预算动作带 `new_budget`；`caps_effective.daily_budget` 只剩用户设的上限。`deploy_api` 有 `new_budget` 就设成这个数，没有（止损的 budget_down）才按 `budget_step_pct`。

自测：T5-a 到 T5-g 先在 2.0.15 上跑出失败再修（谷歌推荐 60 港币的新账号被 5 美元常数卡成 hold、谷歌推荐 12 时 spec 仍用常数 5、日常默认预算 5 上限 10、执行一律加 20%），修后全过；`budget_api.py` 离线自测挂进 tests/run.sh。依赖旧加预算规则的用例按新规则改写：既有判断用例 1 补上当前预算 5 与谷歌推荐 8，仍判 budget_up（只理由变）；T1-a 改为「赚钱的系列不降价，预算没推荐不动、有推荐照做」（原书 after_T1 要 R1 ⇒ budget_up，那是旧的自定加预算规则，老板的决定取代它；§1 复现 R1 现在是 keep）；T4-b、T4-c 里没有推荐时的预算一半由 budget_up 改为 keep。其余判断用例、T2、T3、T4 不变，f_v5 冻结区逐字不变。

真实世界：本版没有碰真实账号；GenerateRecommendations 的请求形状与 recommendation 查询按官方文档写，还没在真实账号上核过，文档没写明是否接受手动 CPC；拿不到推荐时开局交给用户定，日常预算不动。

## 2.0.15（2026-09-26）兜底出价用谷歌推荐出价；keep 不算改动

老板 2026-09-26 定的两件事，不在工程书里。

一，兜底出价是谷歌推荐出价，不用随手写的常数。SOUL 删掉 `cpc.start` `cpc.cap` `cpc.watch`（版本 2.2.0，`MONEY_FIELDS` 同步去掉）。出价上限仍是 min(本 offer 的 bid_cap, config.caps.max_cpc)；两个都没有时用谷歌推荐出价 `google_bid`：词用它自己的首页出价估计，系列按点击加权它的词，报表里没有就用开局时记下的 Keyword Planner 出价；也没有就是未知，`bid_cap_for` 返回 None：campaign.adjust 与 keyword.action 不按出价降价，campaign.launch 不因出价 hold，但 go 不算在上限之内（M3，只提议不执行），日常循环 run.log 记一行「出价上限未知」。`spec.build` 没写出价时用 `brief.google_bid`，也没有就报问题、出价留空，spec 结构不合格建不了，不拿常数顶；只有用户自己写的出价时上限就是这个出价。开局把 Keyword Planner 的出价作为 `google_bid` 带进 brief、判断状态与 `data/inbox/campaigns.json`。报表：CSV 导入认「首页顶部出价估算值」（Top of page bid est.）列，API 查询加 `ad_group_criterion.position_estimates.top_of_page_cpc_micros`，被拒（HTTP 400）就退回原查询；行加可选字段 `top_of_page_bid`（traffic-report schema 同步）。`report_api.py` 加离线自测并挂进 tests/run.sh。

二，keep 不算改动。`last_change_days` 只数真正的改动，keep、continue、hold 不重置计时。之前一条系列只要被判 keep 一次，改动计时每天归零，加预算要求至少隔 `min_days_between_changes` 天，于是永远加不了预算；用户说过 keep 的系列也一样。

自测：T4-a 到 T4-g 先在 2.0.14 上跑出失败再修（港币 3.5 的赚钱系列按 0.25 美元常数被降价、谷歌估计 4.2 的词被降价、开局一律 hold、keep 之后加不了预算），修后全过。原 T1-c 断言「无 bid_cap ⇒ 按 cpc.cap 兜底 bid_down」，规则改了，由 T4-b..e 取代；spec 自测的坏 brief 显式带上 offer 上限 0.25，仍要报「出价超上限」；T2-f 在 T4-a 改写决定文件前后各核一次。样例数据上的判断随之变化：Gadget Test 从 bid_down（按常数）变为 budget_down（佣金低于花费乘 roi_floor），两个词不再被常数降价。既有 12 个判断用例、5 个用户用例、T1-a、b、d、e、f，T2、T3 全部不变。

真实世界：本版没有碰真实账号；API 的首页出价估计字段与中文表头「首页顶部出价估算值」还没在真实账号上核过，字段被拒有退路。

## 2.0.14（2026-09-26）SOUL 是变量，换了就要生效

按工程书 ADSPILOT-JUDGE-FIX-20260926 的 T3（续篇 ADSPILOT-JUDGE-FIX-20260926-PART2）。`load_soul` 按新语法解析 `::BOUNDARY` 行（`never`、`when:<字段><op><字面量>[&...]`、`nodes`、`choices`、`kind`、`builtin`），结果 `soul["boundaries"]` 是 `{name, conds, nodes, choices, kind, builtin, enforced}` 列表；写坏的行（条件、kind、nodes、builtin 任一处）让 `load_soul` 抛 ValueError，不做任何表达式求值。默认 SOUL 五行边界补 `builtin:`，与代码里五个内置边界一一对应。`boundary_hit` 返回 `(名字, kind)`：先查五个内置（原逻辑不动，不依赖 SOUL，删不掉），再按文件顺序查有 `when` 的自定义行；`judge()` 的合规判断从名字表改为 `kind == "compliance"`，响应加 `boundary_kind`（`judgment.schema.json` 同步）。`call_provider` 调插件时带 `--soul <path>`；llm 插件的提示词取这个 SOUL 的节点规则，没带才回退默认 SOUL，指定的读不了就退出码 3（主干退回本地）；jev、soul-api 带上 `--soul` 不受影响；`plugins/judgment/契约.md` 加一条 RULE。默认 SOUL 的 campaign.adjust 一节改成与代码同序（测试总额最先），加顺序守卫：文档与 `local_choice` 代码两边都查。自检 `soul_money` 扩成 `soul`：SOUL 解析失败 fail，默认 SOUL 缺内置行 fail，没有 when 也没有 builtin 的行 warn。`soul/README.md` 写 BOUNDARY 语法。自测：T3-a 到 T3-g 先在 2.0.13 上跑出失败再修（a、b、c、e、g 与 f 的提示词一半是真缺陷，d 只是旧接口不带 kind），修后全过；T3-f 用 127.0.0.1 假端点把 llm、jev、soul-api 三个插件的整条链各跑一遍，不出网；既有 12 个判断用例与 5 个用户用例输出与 2.0.13 逐行一致，f_v5 冻结区逐字不变。工程书外的几处：`builtin` 行的 kind 由代码定，SOUL 写成别的报错；围栏里的 BOUNDARY 行当示例不读；顺序守卫多查一遍代码顺序；T3-g 的对调在内存副本上做，不动仓库文件。

真实世界：本版没有碰真实账号与真实判断端点，只跑了自测与样例数据。

## 2.0.13（2026-09-26）用户决定有时间边界和钱的边界

按工程书 ADSPILOT-JUDGE-FIX-20260926 的 T2（续篇 ADSPILOT-JUDGE-FIX-20260926-PART2）。「用户说了就照做」不变，但用户回答的是说话那一刻的情况，情况变了这条就失效、交回判断。`daily.py` 的 `user_decision(node, target, state)` 逐条判：花钱节点（SOUL `user_decision.no_wildcard_nodes`，默认 campaign.adjust 与 keyword.action）上 `target:"*"` 忽略；过了 `until` 失效，没写 `until` 时按 `created`（或第一次看到那天）加 `default_days`（7 天）；campaign.adjust 从第一次看到起多花 `max_extra_spend`（100 美元，已按 fx 折算）或越过 `stop_loss.test_spend_total` 即失效。第一次看到的日子与当时的 `spend_total` 记进账本新表 `user_decision_anchor`（老账本打开时自动补表），`user-decisions.json` 只读不回写。失效与忽略不新增 needs_human、不改退出码。`report.json` 加可选字段 `user_decisions`（applied、expired、ignored，后两者带 why），schema 同步；run.log 每条失效或忽略一行。`core/loop/使用方法.md`「用户说了就照做」一节写字段、边界与 Agent 当场复述的话。自测：原第二轮的 `target:"*"` 无期限写法改为逐条带 `created`；新增 T2-a 到 T2-f（先在 2.0.12 逻辑上跑出 a 到 e 失败再修），另有一个未越界的控制组照做；T1 与既有判断用例不变。工程书外的两处：日期写坏的条目忽略（why `bad_date`），自定义 SOUL 没有 `user_decision` 段时用上述默认值。

真实世界：本版没有碰真实账号，只跑了自测与样例数据；港币配置下核过 `max_extra_spend` 折成 780 港币、测试总额 2340 港币，只折一次。

## 2.0.12（2026-09-26）钱有单位，出价只有一条规则

按工程书 ADSPILOT-JUDGE-FIX-20260926 的 T1。SOUL 参数加 `money_unit: USD`、`offer.max_bid_ratio: 1.0`、`user_decision`（T2 用），版本 2.1.0，正文加「金额单位」一节，四个节点里的 cpc.cap 改称「出价上限」并给出定义。`load_soul(path, cfg)` 按 `config.fx` 把 SOUL 金额（`MONEY_FIELDS`）从美元折成 `config.currency`，币种不在 fx 里就报错；`judge()` 发现 SOUL 币种与配置不一致就报错。`offer_economics` 过线条件改为「出价 < bid_cap = 每次点击赚的钱 × max_bid_ratio」并返回 `bid_cap`；新增 `bid_cap_for`（min(本 offer 的 bid_cap, caps.max_cpc)，都没有才用折算后的 cpc.cap）与 `cap`（null 用 SOUL 默认值），替换 campaign.launch、campaign.adjust、keyword.action、`_within_caps` 里的全部旧写法；campaign.launch 的新账号首日预算也走 `cap`（工程书没列，同类）。开局 offers 步核对关键词插件返回的币种与 `config.currency`，`picked` 带 `bid_cap`；campaign 步把 `bid_cap` 带进 brief 与判断状态，没写出价就取 min(第一个过线词出价, bid_cap)，建成后把预算、出价、出价上限、offer、每次点击赚多少、币种合并写进 `data/inbox/campaigns.json`。`spec.build` 出价上限取 min(brief.bid_cap, caps.max_cpc)，预算上限走 null 感知。日常循环 campaign.adjust 与 keyword.action 的状态带 `bid_cap`，首日预算走 `cap`，`actions-todo.json` 带 `caps_effective`，`deploy_api` 优先用它（caps 为 null 时不再等于没有上限）。配置模板 caps 四项改为 null 并加说明，schema 允许 null；自检加 `soul_money`（十二项）。自测 T1-a 到 T1-f 全过，既有 12 个判断用例与 5 个用户用例与 2.0.11 逐行一致。

真实世界：港币账户配置（`config.currency=HKD`，caps 全 null）对 Roborock 跑开局 offers 与 campaign 两步 dry-run，出价上限 4.56 港币，系列出价 4.42（第一个过线词 roomba vacuum 的首页出价低位），首日预算 39 港币，判断 go M2，未 apply。

## 2.0.11（2026-09-26）判断是建议，不是闸门

改正一处逻辑错：SOUL 早写了「用户明确说的排第一」，代码没实现，结果判断成了闸门，开局里 `--pick` 账没过就拒、页面检查没过不发、建系列判 hold 不建、没真点过不许启用，都在拦用户。现在一条规矩管全部：用户明确说了就照做，判断照算，作为建议（`advice`）写进输出与账本；用户没说，Agent 按判断走，M1、M2 执行，其余只提议。唯一不因用户一句话放行的是合规姿态（假流量、模拟点击、cloaking、绕资格或封禁、冒充身份、多账号、账号被停后继续或另开）。判断响应加 `decided_by`（user、judge、compliance）、`executes`、`advice`、`user_choice`；调用方只看 `executes`。开局每步加用户口子（`--pick`、`--user publish`、`--user go`、`go --user go`），账没过或政策没核照投，警告带出。日常循环读 `data/inbox/user-decisions.json`，用户说过的照做，判断意见记进账本与 `report.json`。SOUL 边界分成合规姿态与运营边界两组，优先级改为：合规姿态 > 用户明确 > 运营边界 > SOUL 规则。架构总图第 5 节、README、入口文件同步改。

## 2.0.10（2026-09-26）选品第一条

选品第一条是账：有一个词的出价小于每次点击赚的钱，这个 offer 才能投。每次点击赚的钱 = EPC÷100（联盟 EPC 是每百次点击），默认取 7 天与 3 个月里小的那个，按 `config.fx` 换成广告账户币种；词的出价默认用 Keyword Planner 的首页出价低位；月搜索不到 50 的词、出价为 0 的词不算；品牌词只在联盟许竞价品牌词时才算。三个数都在 SOUL 参数里（`offer.bid_metric`、`offer.epc_basis`、`offer.min_keyword_searches`）。新增首发关键词插件 `plugins/keywords/google-ads`（suggest、volume，用户自己的 Google Ads 凭据），`judge.offer_economics` 算账，`launch.py offers` 对 EPC 前 N 家查词算账、输出每家一行账、选中的 offer 带出过线的词；`--pick` 只代表政策核过，账照样要过。CJ offers 带出商家网址。

真实世界：我们的账号对 CJ 前 10 家实测，3 家过、7 家出局（见 `plugins/keywords/google-ads/使用方法.md` 实测记录）。

## 2.0.9（2026-09-25）开局

接入改成「交钥匙」：用户把 Cloudflare 全写钥匙、Google Ads、CJ 三把钥匙放进环境变量，其余全是 Agent。新增主干部件 `core/launch`（开局）：deploy 建落地位、offers 选 offer、page 写页发页、campaign 建系列、verify 真点一次、go 启用、teardown 拆，每步幂等，状态在 `runs/launch/launch.json`。`plugins/deploy/cloudflare-worker` 改为 `plugins/deploy/cloudflare`：不再用 wrangler 与 node，`cf_api.py` 用标准库直接调 Cloudflare API，`setup.py` 一次建好 KV、Worker（带绑定与 secret）、自定义域名（DNS 与证书自动），`publish.py` 推页面与 offer 表（只是 KV 写入，不重新部署），`status.py --roundtrip` 真点一次；Worker 同时服务落地页、/go、/export、/health；隐私与条款页模板；`data/deploy.json` 记落地位在哪，主干循环与 `subid.py pull` 从这里读。Google Ads 插件加 `--enable-campaign` / `--pause-campaign`。选品 `ppc_allowed` 为 null 时 SOUL 不放行，Agent 读 Program Terms 后填 policy 或 `--pick`。

真实世界：用我们自己的钥匙在 `reviews.aixray.dev` 从零到一条系列全程无人跑通并拆净（见 `core/launch/使用方法.md` 实测记录）。自测 26 项。

## 2.0.8（2026-09-25）

README 改成叙事版：这是什么、为什么这么做、一个学员的一天、骨架、「走到哪了」逐部件状态表（有没有碰过真实世界）、「进度记录」按版本叙事、还没做的两块。英文版同步。入口文件与本文件加一条规则：每发一版，CHANGELOG 记细节，README 进度记录记叙事。

## 2.0.7（2026-09-25）

CJ 插件用真实发布者凭据只读实测并按实测改正：Commission Detail 的集合字段是 `records`，单次查询窗口不超过 31 天（脚本按 30 天切段并按 `payloadComplete` 翻页），GraphQL 错误原样带出；Advertiser Lookup 分页取齐；Link Search 要的是推广媒介 ID（新增 `CJ_WEBSITE_ID`），`offers.py --with-links` 批量取点击链接；四个动作全部通过。仓库旧分支各打 `archive/` tag 后删除，main 加保护（禁强推、禁删、线性历史）。

## 2.0.6（2026-09-25）

Data Manager 转化上传在真实账号 validate-only 实测通过（HTTP 200，requestId 返回，无警告），Google Ads 插件 api 路到此全部核完。实测钉下一条：新建的「点击上传」转化操作要传播约一小时 Data Manager 才看得到，期间回 `destination_references NOT_FOUND`，`convert_api.py` 判为 `retry_later`，下一轮循环自动重试。测试用的转化操作、系列、预算、临时目录全部删净，账号恢复原样。

## 2.0.5（2026-09-25）

Data Manager 上传按实测改正：事件带 `destinationReferences`、destination 带 `reference`；`eventSource` 必填（默认 WEB）；错误摘要能读 Google 通用 API 的 `fieldViolations`；建转化操作遇 `DUPLICATE_NAME`（删除后的名字仍被占用）自动加后缀。用带 adwords 加 datamanager 两个 scope 的 token 在真实账号上 validate-only 实测：scope、端点、账号与转化操作解析全通，只剩假 gclid 在 `events[0].destination_references` 回 `NOT_FOUND` 这一条，等首个真实点击的 gclid 再核。

## 2.0.4（2026-09-25）

转化上传的 Data Manager 请求按官方字段映射核对并改正：`accountType`（`product` 已废弃）、`encoding`、数字 `productDestinationId`、RFC 3339 时间、币值金额；整包快速失败与异步处理写进使用方法；`ACCESS_TOKEN_SCOPE_INSUFFICIENT` 判为 needs_reauth，`SERVICE_DISABLED` 判为 needs_human（启用 Data Manager API）。在香港机上对真实端点做了 validate-only 探测：端点与 scope 要求与文档一致。

## 2.0.3（2026-09-25）

Google Ads 插件 api 路补齐并在真实账号实测（建一条日预算 1 港币、建好即暂停的系列，改预算改出价暂停词加否定词，最后连预算一起删净）：`deploy_api.py`（`--spec` 建系列，`--actions` 执行主干动作，`--remove-campaign` 删；默认 dry-run，`--validate-only`，中途失败回滚，出价按计费单位取整重试）；`convert_api.py`（自动建「点击上传」转化操作；上传按 Google 2026-09 口径走 Data Manager API，refresh token 缺 datamanager scope 时退出码 2 报 needs_reauth；拒付撤回走转化调整）；`gads_api.py` 公用客户端。主干循环在 `deploy_mode:api` 且凭据齐时自动执行动作与上传，凭据缺失自动退回 manual。实测发现两条平台口径写进使用方法：v25 建系列不认 startDate；新接入的 uploadClickConversions 已被限制。

## 2.0.2（2026-09-25）

Google Ads api 路对齐 Google 新政策：developer token 2026-09-09 起废弃，权限级别由 OAuth 所属的 Google Cloud 项目决定；`report_api.py` 不再强制要 developer token（过渡期有就带），REST 版本默认 v25。契约、使用方法、manifest 同步改。

## 2.0.1（2026-09-25）

拆掉回流通道：删除 `plugins/report/feishu` 与 report 这一类插件口子，循环不再往外发任何东西，哨兵只写本地日志。学员会不会用看社区机器人的对话日志；要看某个人跑得怎么样，让他贴 `runs/<id>/report.json` 与 `run.log`（老板 09-25 定）。架构总图第 6 节、README、config 模板、manifest schema、自测清单同步改。

## 2.0.0（2026-09-25）第一个 AI 范式版本

定位改为开源免费的基座加插件：执行者是用户自己的 Agent，仓库是使用方法加标准库脚本，不是要编译的程序。判据一条：对外部 API 说话的是插件，其余是主干。公益期判断引擎免费（便宜模型加 Jev），商业化等开源稳定再说。

主干（`core/`）：Agent 适配与能力自检（`selfcheck.py`、`ilang_runtime.py`，三份入口文件同内容）；落地页模板与合规检查（`lp_check.py`）；判断接口（`judge.py`，iLang v5 f_v5 冻结在本地，提供者只做感知层，SOUL 边界强制 M8）；sub-id 归因与对账（`subid.py` SQLite 账本、`reconcile.py` 五桶输出、拒付反标）；无人值守日常循环（`daily.py` 九步幂等、退出码、systemd 与 cron 模板、`sentinel.sh`）；schema 自检（`validate.py`，标准库 JSON Schema 子集）。

插件（`plugins/`）：`traffic/google-ads`（spec、manual deploy、CSV 与 API 两条 report 路、离线转化与调整文件）；`affiliate/cj`（offers、link、commissions GraphQL 与 CSV 退路、chargebacks）；`judgment/llm`、`judgment/jev`、`judgment/soul-api`；`report/feishu`（收集接口加 webhook，发前扫凭据与 gclid）；`deploy/cloudflare-worker`（/go 铸 token 存映射 302，/export 拉回）；`keywords`、`ipintel` 只有契约；`_template`。

其他：`schemas/` 六份；`soul/default.soul.md` 默认 SOUL（参数围栏加七节点规则加五条边界）与 SOUL API 接口说明；`reference/ilang` 钉版本 runtime（2026.09.23-65222aa76c8d）与正典校验器；`tests/run.sh` 21 项自测全过（CI）；旧 Go 代码打 tag `v1-go-archive` 后从主分支移除。

已知未完（进 2.0.x）：Google Ads api 路的 deploy 与转化上传；Jev 请求形状按接入文档锁死；所有插件 `status` 为 alpha，七天无人值守验收未做。

## 1.x（Go 版本，归档）

见 tag `v1-go-archive` 与 `reference/HANDOFF-v1.md`。
