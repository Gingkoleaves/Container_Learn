# Agent Sandbox 真实使用实践：从使用者到实现者

核对日期：2026-11-02。这里的“真实使用”指自己部署或连接产品，完成可复现任务并处理失败；以下是待执行的学习任务，不代表已经获得生产使用经验。

推荐组合：**OpenSandbox 本地体验 + Kubernetes Agent Sandbox 主项目**。E2B 作为可替代的 SDK 体验，不要求三套都部署。沿用每周 35h 总预算，不额外增加学习时数。

## 1. 选型依据与公开入口

| 项目 | 核查到的官方入口 | 在本计划中的作用 |
| --- | --- | --- |
| [OpenSandbox](https://github.com/opensandbox-group/OpenSandbox) | README 有 Docker 本地服务、Python SDK 的创建/命令/文件/销毁示例；原 alibaba/OpenSandbox 地址已重定向 | W2 用约 6h 体验自托管执行服务；默认先走 Docker，不提前部署它的完整 Kubernetes 后端 |
| [Kubernetes Agent Sandbox](https://github.com/kubernetes-sigs/agent-sandbox/blob/main/examples/quickstart/README.md) | Quickstart 覆盖控制器、扩展资源、Router 和 SDK；强化运行时需另配 | W5–W6 用于生命周期、预热池、实际运行时验证与源码贡献 |
| [E2B](https://github.com/e2b-dev/E2B) | README 有 Python/JS SDK、API key 上手及自托管指南 | 可替换早期 SDK 体验；使用托管服务需账户/key，使用 SDK 不等于自己部署了底层基础设施 |
| [Daytona 原仓库](https://github.com/daytonaio/daytona) | 当前显示归档；README 说明原仓库不再维护、核心开发已转私有 | 仅作产品参考，本轮不选它作为主要开源贡献仓库 |

推荐 OpenSandbox 是基于本地 Docker 入口与当前学习环境的匹配，不是性能或安全排名。各产品的实际隔离边界由后端与配置决定，不能仅凭“sandbox”名称判断。两个项目共用任务和结果格式即可；前期不开发通用多后端框架。

## 2. 真实任务：小型数据分析工作区

自己准备一个几十行的虚构订单数据文件 orders.csv，字段为 order_id、category、amount。包含空金额、重复订单号和一行非法金额；在本地事先写下有效订单数量与各类别金额总和的正确答案。

完整流程：

1. 从客户端创建沙箱，记录 sandbox ID、镜像、SDK/server 版本和创建耗时。
2. 上传 orders.csv 与 analyze.py；先用 Python 标准库 csv/json 完成，不为安装 pandas 耗费第一轮时间。
3. 在沙箱中执行脚本，保留 stdout、stderr、退出状态；生成 summary.json 与 rejected_rows.json。
4. 下载两个结果文件，对照本地事先算好的答案。下载成功不能替代结果正确性检查。
5. 在同一沙箱中修改去重规则并再次执行；验证输入文件仍在，结果确实更新。
6. 新建另一个沙箱，验证它没有前一个工作区的文件；不要把同一会话内的状态复用称为跨实例持久化。
7. 显式销毁自己创建的沙箱，再从客户端查询状态；自托管时同时检查底层资源。若销毁是异步行为，记录实际完成时间。

这条任务比 hello-world 多出的经验是：输入输出、执行错误、状态复用、结果校验和资源结束方式。它也直接提供后续生命周期测量的真实负载。

## 3. W2 上手：6h，替换原预算中的扩展内容

| 用时 | 操作 | 产物 |
| --- | --- | --- |
| 1.5h | 按 OpenSandbox README Getting Started 在专用 Linux Docker 环境启动服务；先记录所用 release/SDK 版本 | deployment.md，服务健康与首次创建记录 |
| 1h | 运行 README 的 SDK 示例，确认命令、文件读写与 finally 销毁 | 原始日志，不只截图 |
| 2h | 完成上面的订单分析流程 | 输入、脚本、预期答案、下载结果 |
| 1h | 制造一次脚本错误，修正后在同会话重跑；验证新会话文件隔离 | before/after、会话 ID 与错误分类 |
| 0.5h | 检查清理、写使用笔记 | commands.md 与未解决问题 |

官方示例入口：[OpenSandbox README](https://github.com/opensandbox-group/OpenSandbox#-getting-started)；若页面锚点变化，在 README 搜索 Getting Started。按当时选定版本的示例使用 SDK，不把本文作为固定 API 签名保证。

预算来源：W2 原 rootfs 扩展 5h 中移出 3h（保留关键 pivot_root/proc 理解），OCI/runc 深入阅读 12h 中移出 2h，测试整理 2h 中移出 1h。保留 runc 主生命周期、Go 取消与测试。推迟的细读用 W3 的源码时间按实际问题补，不重复做完整手工 Runtime。

若服务部署持续卡住，6h 内先交付诊断；下周用缓冲继续，或用已有账户的 E2B 跑同一任务。没有 API key 也不影响 Linux/OCI 主线，不为体验默认购买服务。E2B 上手按 [官方 README](https://github.com/e2b-dev/E2B#run-your-first-sandbox)，命令执行 SDK 与 Code Interpreter SDK 的能力入口分开核对。

## 4. W5–W6：把任务迁到 Kubernetes Agent Sandbox

参考 [Secure Quickstart](https://github.com/kubernetes-sigs/agent-sandbox/blob/main/examples/quickstart/README.md) 与 [Python SDK Quickstart](https://github.com/kubernetes-sigs/agent-sandbox/tree/main/examples/python-sdk-quickstart)。安装控制器与 Router，使用匹配版本的 SDK，先跑一遍官方示例，再迁移数据分析任务。

W5 原有部署 10h 内：部署与 SDK 配置 5h，任务迁移 3h，状态与运行时证据 2h。首次迁移保留 Python 驱动即可；W6 的 Go 测量器围绕生命周期与记录实现，不要求把每个应用脚本重写成 Go。

必须记录从客户端到执行环境的分层：SDK → Router/执行 API → 沙箱内执行服务，以及控制器如何维护 Sandbox/Pod；具体结构以所选版本代码为准。客户端连接失败、Pod 未就绪、命令非零退出是不同故障，分别采集证据。

W6 原有失败/清理测试 7h 与基线测量 5h 内，完成：

- 命令超时：运行有界的 sleep，设置更短的客户端/命令超时，检查超时后任务是否仍运行；客户端放弃等待不自动等于远端任务终止。
- 执行错误：脚本主动非零退出，保留 stderr 与任务标识。
- 结果传输失败：先完成执行，再模拟下载路径错误，判断是否需要重新执行；涉及写操作时不要无条件重试。
- 会话清理：正常结束、客户端异常中断后的资源行为分别记录；依据显式删除与实际配置的 TTL，不假定 SDK 自动清理全部资源。
- 用相同订单任务对照新建与 WarmPool 领取；记录到首条命令成功和结果可取回的时间，沿用主指南测量协议。

## 5. W6：接一个最小 Agent 工具循环（4h）

参考官方 [Sandboxed Tools Example（Go）](https://github.com/kubernetes-sigs/agent-sandbox/tree/main/examples/sandboxed-tools)。该示例展示 Agent 循环在沙箱外、工具执行在沙箱内，并在多次工具调用间复用一个沙箱的模式。

任务设为“检查订单数据，写分析脚本，运行并解释异常行”。最多 5 次工具调用，记录每次输入、输出、沙箱 ID 和耗时，最终核对下载结果。模型凭证保留在外部客户端；无模型账户时先用固定工具调用序列验证集成，标注“脚本化工作流”，以后再连接已有模型完成一次真实循环。

4h 从 W6 驱动器 14h 中拨出，保留 10h 用于生命周期与数据记录；不扩展前端、多 Agent、浏览器自动化、计费或完整 MCP 平台。重点解释“多次调用为什么复用环境”和“失败后如何恢复”。

## 6. 如何比较，怎样算获得使用经验

两套实现至少各完成一次完整分析任务，并复跑一次，使用同一输入、相同语义与预期答案。记录：部署工作量、创建方式、命令结果形式、文件传输、状态复用、超时、删除、可观察信息与遇到的问题。

本地 OpenSandbox 与其他机器/云端的 E2B 或 K8s 环境只比较功能与操作体验；网络、机器和镜像不一致时不宣布谁更快。性能结论留给同环境受控实验。

交付文件放到同一个学习仓库：

- examples/order-analysis/：输入、脚本、预期答案、结果校验。
- experiments/sandbox-usage/：两套后端各自的驱动与配置记录。
- docs/usage-journal.md：至少 3 次会话的运行记录和一次失败恢复。
- docs/sandbox-comparison.md：比较表与证据链接。
- docs/agent-tool-demo.md：工具循环记录；注明真实模型或脚本化序列。

简历表述在执行后据实填写：“自托管 OpenSandbox 并使用 Kubernetes Agent Sandbox 执行数据分析任务，实现文件传输、会话复用、失败恢复与清理验证；对 Claim 生命周期进行测量和测试。”只完成 SDK 云服务体验时明确写云服务，不写自托管；仅跑示例时不写生产部署。

贡献题从这些实际使用问题中选择：错误信息无法区分层次、示例遗漏清理步骤、超时行为缺少测试、状态等待或结果传输边界。先验证版本和配置，查重复 Issue，再决定是否属于上游缺陷。
