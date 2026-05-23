# 网上有偿"赏金 / Debug"任务与接单平台 · 深度分析

> 2026-05 调研。配合 MAW 工作流食用：决定 `scrapers/` 优先对接哪些源、
> 哪些任务流到哪条 worker pipeline、哪些场景必须保留人工闸门。

---

## 一、平台总览：按任务性质七大类

| 类别 | 代表平台 | 典型任务 | 单价区间 | AI 接受度 | 我的优先级 |
|---|---|---|---|---|---|
| A. 开源代码悬赏 | Algora · IssueHunt · Opire · Gitcoin · Replit Bounties | 修 bug / 加 feature / 写测试 | $50 - $2000 | ⚠️ 灰色（看 maintainer） | ★★★ |
| B. 安全漏洞悬赏 | HackerOne · Bugcrowd · Intigriti · Immunefi · Code4rena · HackenProof | 找漏洞、写 PoC、写报告 | $100 - $100K+ | ❌ 严打 AI slop | ★ |
| C. 通用自由职业 | Upwork · Fiverr · Toptal · Freelancer · PeoplePerHour | 任意软件/内容/咨询 | $15 - $200/h | ✅ 透明披露即可 | ★★★★ |
| D. 程序员专属外包 | Codementor · Codeable · Arc.dev · Lemon.io | 1:1 debug / 短期项目 | $25 - $150/h | ✅ 友好（披露） | ★★★★ |
| E. 中文圈接单 | 程序员客栈 · 码市 · 猪八戒 · 解放号 · 快码众包 | 国内中小企业外包 | ¥500 - ¥50000/单 | ⚠️ 客户多不知情 | ★★ |
| F. AI 训练数据 / RLHF | Mercor · Scale (Outlier) · Surge AI · Pin | 给 AI 评分、写示范、专家答疑 | $15 - $1000/h | — (你就是 AI 训练员) | ★★★ |
| G. Web3 / Crypto | Galxe · Layer3 · Dework · Bountycaster · Immunefi | dApp 开发、营销、智能合约审计 | $50 - $200K | ⚠️ 看项目方 | ★ |

---

## 二、A 类（开源代码悬赏）—— 最贴近你工作流的场景

### 1. Algora（最主流）
- **任务**：企业把 GitHub Issue 挂赏金，PR 合并自动放款。
- **典型单价**：$100-$2000，主流落在 $200-$500（如 Cal.com 经常挂 $500 任务）。
- **抽成**：约 9%（平台收取）。
- **AI 政策**：未明文禁止，但每个组织 maintainer 自决。多数 maintainer 看到明显 AI 生成的"slop PR"会直接拒。
- **痛点**：① 需 GitHub 实名账号 + Wise/Stripe 收款 ② 单任务"在路上"周期 1-4 周 ③ 多人抢同一个任务，没合并就白做。
- **AI 工作流适配**：你的 `maw` repo 的 `code_worker` + `critic` + `senior_reviewer` 链路就是为这个场景设计的。但**接单决策必须人工**：先看 issue 是否合理、维护者是否活跃、是否有人在做。
- **实操**：用 `scrapers/algora.py` 拉所有 open bounty，按 `reward / 估算工时` 排序，人工挑前 5 个让 `code_worker` 出 draft PR，自己 review 后再提交。

### 2. IssueHunt
- **任务**：与 Algora 同型，更早期（2018 起家），客户偏日本 + 一些大牌（AntDesign、Jekyll）。
- **抽成**：**10%**。
- **AI 政策**：与 Algora 同——maintainer 决定。
- **优劣**：单子比 Algora 少；好处是竞争也少一点。

### 3. Opire（新秀，2024 起）
- **特色**：**任何人**都能给任意公开 GitHub issue 挂赏金（不需要 repo owner 同意），可"众筹"加码。
- **抽成**：**仅 4%**（明显比 Algora/IssueHunt 低），且只在结算时收。
- **单价**：$50-$500 主流，少量到几千。
- **AI 政策**：与上同。
- **风险**：发起人和 maintainer 可能脱节，导致就算你的 PR 写得好，maintainer 不合并就拿不到钱。

### 4. Gitcoin
- **特色**：Web3 出身，现在也支持普通 OSS。已累计发放 $60M+。
- **任务**：偏 Web3（Solidity、Rust、TypeScript dApp），也有传统 OSS。
- **单价**：$50-$200K（含 grants）。
- **AI 政策**：宽松；但 Web3 圈对代码质量要求高，AI slop 会被骂。

### 5. Replit Bounties
- **状态**：**Bounty Hunter 项目已停止接受新申请**（2024 起）。仍可发布需求方端，但接单方端冷淡。

### Algora 实测数据点
> 来源：dev.to 上一位独立开发者用 AI agent 跑 Algora 一段时间的复盘
- "FAANG 资深工程师时薪更高，AI 加持下你接单时薪可观但不变态。"
- 全自动无人工 review 的 PR **30-40% 残次率**，根本提不交。
- 价值在于"复利"：随着 prompt 和工具链优化，你接单效率会上升。

---

## 三、B 类（安全漏洞悬赏）—— 高单价 ≠ 高 ROI

### 平均赏金对比

| 平台 | 平均单笔 | 顶级单笔 | 主营领域 |
|---|---|---|---|
| HackerOne | $500 – $5,000 | $100,000+ | 综合（Web + 移动） |
| Bugcrowd | $300 – $3,000 | $50,000+ | 综合 |
| Intigriti | （未披露具体均值，研究员反馈最好） | 与 HackerOne 接近 | 欧洲偏多 |
| Immunefi | $5,000 – $50,000 | **$10M**（DeFi 最高） | Web3 / DeFi |
| Code4rena | 比赛制，按贡献份额 | 单赛事池 $100K-$1M | 智能合约审计 |
| Sherlock | 持续审计 | $200K+ | 智能合约 |
| HackenProof | $1,000 – $20,000 | $1M+ | Web3 综合 |

### 为什么我把 B 类放最低优先级

1. **平台明确严打"AI slop"**：GitHub 已经收紧政策；HackerOne 要求 PoC 可复现；低质量 AI 报告被发现可能封号。
2. **业务逻辑漏洞、auth bypass、IDOR** —— 这些高价漏洞**严重依赖人类直觉**，AI 目前胜任度差。
3. **学习成本**：从零到能稳定挖到 medium 级别漏洞，至少 6 个月专职学习。
4. **付款慢且窄**：从提交到 triage 到付款常常 30-90 天。

### 适合用 AI 介入的场景（有限）
- **自动化 recon**：子域名爆破、参数模糊、historical CVE 比对
- **报告写作**：你自己挖到漏洞，AI 帮你写规范的 markdown 报告
- **CVE 监测**：拉 GitHub Security Advisory，让 AI 判断哪些影响你监控的 stack

---

## 四、C 类（通用自由职业）—— 现金流最快的入口

### 平台对比

| 平台 | 抽成 | 时薪中位 | AI 政策 | 启动门槛 |
|---|---|---|---|---|
| **Upwork** | 5-20% 滑动 | $70-$150（美区）<br>$25-$70（东欧） | **要求披露**；2026 Q1 起加了 AI 技能认证 | 中（要 portfolio） |
| **Fiverr** | 20% 固定 | $15-$300/单 | **允许**，要求披露 + 不重复内容 | 低（一键开店） |
| **Toptal** | 0（向客户加价） | $60-$200+ | （未明示，按合同走） | 高（top 3% 录取） |
| **Freelancer.com** | 10%（min $5） | $20-$80 | 类似 Upwork | 低 |
| **PeoplePerHour** | 与 Fiverr 类似 | 低 | 类似 | 低 |

### AI 政策要点（关键）

**Fiverr** 明文允许 AI，前提：
1. 你拥有交付内容的版权
2. 不能批量同一份内容卖给多客户
3. 客户问就如实披露
4. 2026 已上线 "AI Verified" badge，主动披露反而提高转化

**Upwork** 要求"项目中使用 AI 必须如实告知客户"，并加了 AI 技能认证；持证客户接单成功率高 15-25%。

### 适合用 MAW 工作流的高 ROI gig 类型

把 Fiverr 上"AI 友好"的 gig 翻一遍，下面这些可以直接套你的 4 个 worker：

| Gig 类型 | 单价 | MAW 哪个 worker | 备注 |
|---|---|---|---|
| **B2B 市场调研报告** | $200-$1000 | `research_worker` | 计划里推荐的首条管线 |
| **竞品分析** | $150-$500 | `research_worker` | |
| **SEO 长文撰写** | $50-$300/篇 | `content_worker` | 客单价低，但量大 |
| **Excel/CSV 数据清洗** | $50-$300 | `data_worker` | 需要在 worker 加 pandas 工具 |
| **简单 React/Vue 组件** | $50-$500 | `code_worker` | 客户提供 design，AI 直接出代码 |
| **代码 debug**（指定栈 trace + 仓库片段） | $25-$150 | `code_worker` | 高频小单，Codementor 也吃这块 |
| **Python 自动化脚本** | $100-$800 | `code_worker` | 爬虫/数据处理/文件处理 |
| **PDF→ 结构化数据** | $100-$500 | `data_worker` | OCR + LLM 抽取 |
| **公司名单 / Lead Gen** | $200-$1500 | `research_worker` | 用 WebSearch 工具 |
| **博客→ 短视频脚本拆解** | $50-$200 | `content_worker` | |

---

## 五、D 类（程序员专属外包）—— 最适合做"debug"

### Codementor（debug 任务集中地）

- **两种业务**：
  - **Mentorship（1:1 直播）**：起价 $10 / 15 分钟（折时薪 $40）
  - **Freelance Jobs**：项目制
- **响应速度**：要求 6 分钟内接入；适合做"急救型 debug"。
- **AI 友好度**：客户期待你**实时 debug**，纯 AI 直接转发的会被差评；但你用 AI 在屏幕外辅助没问题。
- **典型 debug 任务**：JS / Python / React / Node / SQL 报错，框架版本兼容，部署失败。
- **MAW 适配**：人工接单 + AI 副驾。你边和客户对话，边把 stack trace 喂给 `code_worker` 产候选修复，人工筛选输出。

### Codeable
- 专注 **WordPress** 生态。
- 时薪 $80-$160，需通过审核（拒绝率高）。
- 任务质量高、客户都是有付款能力的小企业。
- **AI 适配**：WP 插件冲突调试、theme 改动——`code_worker` 提供草案，人工提交。

### Arc.dev / Lemon.io
- 远程长期合同为主（非短任务），月度结算。
- 适合你想"AI 提效自己输出"，而非"AI 替你接单"。

---

## 六、E 类（中文圈）—— 利润压得很狠

| 平台 | 定位 | 抽成 | 痛点 |
|---|---|---|---|
| **程序员客栈** | 中高端，明码标价，12 小时对接 | 较合理 | 单量比国外少 |
| **码市**（CODING 系） | 互联网外包 | 标准 | 客户偏技术，规范较好 |
| **猪八戒网** | 中小微企业、入门级 | **高抽成 + 低价竞争** | 不适合专业开发者 |
| **解放号 / 快码众包 / 一品威客** | 政企外包为主 | 看项目 | 周期长、回款慢 |

**建议**：中文圈短期不是 AI 工作流的主战场——客户对"AI 生成"敏感度低（潜在欺诈风险高）、定价不透明、纠纷成本高。先用海外 USD 平台跑通模式。

---

## 七、F 类（AI 训练数据）—— 你成为"被训练的 AI 训练员"

### 顶级平台对比

| 平台 | 通用时薪 | 专家时薪 | 特点 |
|---|---|---|---|
| **Outlier**（Scale AI） | $15-$50 | $30-$50（专业领域） | 入门门槛低 |
| **Mercor** | $95 平均 | 顶级 $200-$1000/h | 30K+ 专家、日支付 $1.5M |
| **Surge AI** | — | **医生 $250-$450/h<br>VC/C-suite $500-$1000/h** | 顶级专家网络 |
| **Pin.com** | 中端 | — | 新兴 |

### 你能不能用 AI 干"训练 AI"的活？
- **理论**：能；很多任务就是给两个回答评分、写改进示范、构造对抗样本。
- **现实**：这些平台**会检测**你的回答是否 AI 生成（一致性、风格、refusal pattern）。被发现立即封号 + 不付薪。
- **唯一合法路径**：你是真专家（医生、律师、PhD），用 AI 辅助提速；不能纯 AI 顶替。

---

## 八、G 类（Web3）—— 高波动，高奖金，高门槛

- **Immunefi**：DeFi 漏洞最大池（单笔 $10M 顶端）；门槛极高，纯 AI 几乎做不了。
- **Code4rena / Sherlock**：智能合约审计赛制；纯专家场。
- **Galxe / Layer3 / Dework**：偏运营/营销/简单 dev 任务（写文档、做翻译、做组件），单价低（$20-$200）。
- **整体警告**：项目方跑路风险、付款是代币（波动 + 税务复杂）；除非你已在 Web3 圈，否则别作为主业。

---

## 九、关键决策矩阵（你的 MAW 工作流 × 平台）

> "推荐自动化等级"：0=完全人工 / 5=完全自动

| 平台 | 是否在 `scrapers/` 优先实现 | 推荐自动化等级 | MAW 哪个 worker | 第一周可入金 |
|---|---|---|---|---|
| Fiverr（自己上架 gig） | ❌（不是抓任务，是被动接单） | 3 - 出货前必须人工 review | research / content / code / data | ✅ |
| Upwork（投标） | ✅ 写 `upwork.py` 抓 job 列表 | 2 - 投标文案人工把关 | research / code | ✅ |
| Codementor Freelance | ✅ | 2 - debug 必须实时对话 | code | ✅ |
| Algora | ✅（已实现） | 2 - 接单决策人工 | code | ❌（合并周期长） |
| IssueHunt | ✅ 复用 Algora 适配 | 2 | code | ❌ |
| Opire | ✅ 复用 | 2 | code | ❌ |
| Gitcoin | ⚠️ Web3 才需要 | 1 | code | ❌ |
| HackerOne / Bugcrowd | ❌ | 0 - 全人工 | — | ❌ |
| Immunefi / Code4rena | ❌ | 0 | — | ❌ |
| 程序员客栈 / 码市 | ⚠️ 后期 | 1 | code / content | △ |
| Outlier / Mercor / Surge | ❌（违反 ToS） | 0 | — | — |

---

## 十、推荐落地顺序（与 MAW MVP 排期对齐）

### 第 1 周（立即出金）
1. **Fiverr 开店**：上 3-5 个 gig（B2B 调研、Excel 清洗、Python 脚本、SEO 文章、React 组件 debug）。
   - 在 gig 描述里**主动标注 "AI-assisted, human-reviewed"**，吃透明度红利。
   - MAW 用法：客户下单 → 你把 brief 喂入 `examples/demo_research.py` 流程 → 人工 review → 提交。

2. **Codementor 注册成 Mentor**：写 2-3 个擅长栈（如 Python + React + Postgres），等 debug 单。
   - MAW 用法：客户 stack trace → `code_worker` 出修复草案 → 你边对话边筛选。

### 第 2-4 周（积累信誉）
3. **Upwork 投标**：写 `scrapers/upwork.py` 拉 RSS，每天 `research_worker` 生成 5 份个性化投标文案，人工选投。
4. **Algora 选择性接单**：每周扫一次开放 bounty，人工挑 1-2 个你熟悉栈的 issue，让 `code_worker` 出 PR。

### 第 2-3 月（规模化）
5. **B2B 调研 SaaS 化**：把 `research_worker` 包装成定制订阅（如每周 1 份竞品周报，$199/月），通过 LinkedIn / cold email 拓客。
6. **垂直 SEO 站群**：选 1 个低竞争领域，每天日产 3-5 篇文章（`content_worker` + WordPress webhook）。

### 永远不做（短期）
- ❌ HackerOne / Bugcrowd 全自动刷漏洞
- ❌ Outlier / Mercor 用 AI 顶替（违反 ToS、封号风险）
- ❌ 猪八戒 高抽成赛道
- ❌ 任何要求"全程隐瞒 AI 使用"的客户

---

## 十一、特别注意事项

### 1. AI 生成内容披露 = 合规底线
- Fiverr / Upwork 明文要求披露。Codementor 客户期待"你"在工作。
- 隐瞒被发现 → 封号 + 拒付 + 差评 → 沉没成本极高。

### 2. 收款通道选择
- **海外平台首选**：Stripe + Wise（个人）/ Mercury（公司）
- **避免**：PayPal（中国账户经常冻结）、纯加密货币（税务复杂）
- **国内平台**：支付宝/微信支付，但要注意 PR/合同留痕

### 3. 反封号
- 1 个平台 = 1 个账号 + 1 个手机号 + 1 个收款渠道，**不要重复**
- IP 用本地住宅 IP（云服务器 IP 会被风控）
- 不同平台用不同语气和文风（自动生成的同质化内容会被关联）

### 4. 法律 / 税务
- 美区平台：年入超 $600 会收 1099 (Stripe Tax)；新加坡/HK 公司是常见落地
- 中国大陆：自由职业收入并入综合所得纳税

---

## 十二、参考资料速查

详见对话中 `WebSearch` 返回的引用。下面是按本文章节的源映射：

- 二节 Algora 数据：Algora 官方 docs + dev.to 实测帖
- 二节 IssueHunt / Opire：DEV Community 对比文 + Opire 官网
- 三节 漏洞均值：Technary、CloudSEK、Sherlock 2026 综述
- 四节 Upwork/Fiverr 费率与 AI 政策：Fiverr Help Center、Upwork Support
- 五节 Codementor：Codementor 官网 + Flexiple 评测
- 六节 中文圈：知乎、CSDN、掘金近期帖
- 七节 RLHF 平台：Built In、Mercor 官方、Surge AI 报道
- 八节 Web3：Sherlock 综述、HackenProof、proxies.sx 综述
