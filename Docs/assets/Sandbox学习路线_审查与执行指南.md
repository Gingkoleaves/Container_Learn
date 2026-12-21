# 从 OS 基础到 Agent Sandbox：学习计划审查与执行指南

审查日期：2026-11-02；已按用户确认的每周 30–40 小时修订。执行区间：2026-11-02—2027-01-31。基于用户提供的三个月原计划；原文提到的 xv6/rCore/Rust 经历视为待自测确认的前提。本文中的工时、门槛、样本数和申请数量是规划建议，不是官方要求或就业承诺。

基础阶段请直接使用 [前四周课程与实验手册](Sandbox学习路线_基础阶段课程与实验.md)。该手册包含已核对的公开课程、章节、roadmap、实验入口和工时，并替代本文第 5、7 节中前四周的概括性安排。完整网络实验调整到 W3，W1 的 seccomp 实际配置对照移至 W2。

## 1. 审查结论

用户已确认每周可投入 30–40 小时，12 周共有 360–480 小时。按每周 35 小时、合计 420 小时安排，合理终点提升为：完成 Linux/OCI/containerd 实验，追踪 gVisor 一条系统调用路径，构建可复现的 Go 沙箱生命周期项目，完成一项带测试的开源贡献，并做 KVM API 与 Kata 运行对照。containerd、gVisor 和 Controller 仍只各读明确的一条路径，不以通读全部源码为目标。

建议主线：**Linux 隔离 → OCI/runc → containerd 生命周期 → gVisor 运行验证 → Agent Sandbox 生命周期与领取延迟 → 一项贡献。** KVM API 实验纳入计划，Kata 运行对照以硬件支持为前提；eBPF 仅在具体问题需要时使用。职业标签可保留 Sandbox/Runtime，但投递覆盖 Go 系统研发、云原生研发、计算平台等相邻岗位。

原计划最好的三点：已有 OS 基础不重复上整套课程；学习、交付与申请并行；一个主项目贯穿三个月。这三点继续执行。

| 原计划条目 | 审查判断 | 修改后的执行规则 |
| --- | --- | --- |
| 第一周完成 runc、Shim、runsc 与对比报告 | 与原来的第 2–4 周安排重叠，环境调试未计时 | 第一周完成 Linux 隔离与 Go 起步；runc、Shim、runsc 分别安排到第 2–4 周 |
| 两周内既补 Go 又读大型 Runtime | Go 基础与工程熟练不是同一门槛 | 第 2 周完成可取消并发任务与测试，源码阅读随后按一条路径推进 |
| 第 5 周学完 CRI/CRD/Controller 并写 Controller | 层次过多 | 先学对象、事件、OwnerReference、Reconcile；直接修改主项目测试，不另造完整 Operator |
| Agent Sandbox + gVisor 即等于安全沙箱 | 部署与实际运行时选择必须分别验证 | 检查 RuntimeClass、节点 handler 与 runsc 运行证据 |
| WarmPool 或 gVisor Trace 二选一 | 两者工程入口与构建成本差异很大 | 首选 Claim/WarmPool 的一个行为与测试；gVisor 内核模块深入作为备选 |
| 第 9–10 周固定插入 KVM/Kata | 打断贡献阶段，硬件也未确认 | 贡献提前到第 7–8 周，第 9–10 周限时做 KVM/Kata，不深入完整 VMM |
| 第 11 周才做开源 PR | 留给复现和 Review 的时间太少 | 第 3 周浏览问题，第 5 周定题，第 7–8 周提交最小有效贡献 |
| 三个月后争取顶级团队 | 可作方向，无法当作验收标准 | 验收代码、实验和表达；面试与录用独立追踪 |

## 2. 公开资料核查与技术纠偏

1. **Agent Sandbox 资源属实，但它是管理层。** 官方仓库有 Sandbox 及可选扩展 SandboxTemplate、SandboxClaim、SandboxWarmPool。Quickstart 默认基础 KIND，强化运行时需要另行配置；不要把安装 CRD 当作已经启用 gVisor。[官方 Quickstart](https://github.com/kubernetes-sigs/agent-sandbox/blob/main/examples/quickstart/README.md)
2. **运行时不是一条适用于所有入口的固定链。** Docker 常见路径是 CLI → dockerd → containerd → Shim → OCI Runtime；Kubernetes 路径是 kubelet → CRI 服务（如 containerd 的 CRI 实现）→ Shim → OCI Runtime，不经过 dockerd。runc 负责 OCI 生命周期操作，Shim 在容器运行期间承担管理角色；通过选定版本文档与进程树验证具体实现。[containerd Runtime v2](https://github.com/containerd/containerd/blob/main/docs/runtime-v2.md)
3. **RuntimeClass 不是安装器。** 它引用节点已配置的 runtime handler；只写 runtimeClassName 不会自动安装 runsc。[Kubernetes RuntimeClass](https://kubernetes.io/docs/concepts/containers/runtime-class/)
4. **不要沿用“gVisor 默认 ptrace”的旧教程。** 官方平台指南说明默认平台已改为 systrap；它不要求 KVM。KVM 平台与 Kata 的 VM 模型也不能直接画等号。[gVisor 平台指南](https://gvisor.dev/docs/architecture_guide/platforms/)
5. **宿主追踪与客户系统调用不是一一对应。** 用 runsc 的系统调用日志观察客户程序，用宿主进程树/日志解释 Sentry 的宿主行为。先做 getpid、文件读取等小工作负载，不把 perf/eBPF 安装成功当成掌握可观测性。[gVisor 调试指南](https://gvisor.dev/docs/user_guide/debugging/)
6. **KVM 实验有明确原始出处。** IIT Bombay 的名称是 Programming Assignment 1: Build your own hypervisor using the KVM API；是虚拟化课程的选段，不必整门重学。[实验原文](https://www.cse.iitb.ac.in/~mythili/virtcc/pa/pa1.html)
7. **LFX 日期核实通过，但仍为 Planning。** 2027 春季批次为三个月全职；学生申请 2 月 3 日 00:00 UTC 至 2 月 16 日 23:59 UTC，即北京时间 2 月 3 日 08:00 至 2 月 17 日 07:59。计划 3 月 8 日开始、5 月 28 日结束；具体项目与参与资格另查。[官方时间表](https://github.com/cncf/mentoring/blob/main/programs/lfx-mentorship/2027/01-Mar-May/README.md)

上述 1–7 为来源可核查事实与据此作出的技术解释。下面的工作量分配和项目选择是针对当前约束的建议。

## 3. 与公开学习路线的对照

| 公开路线/课程 | 值得借鉴 | 本计划采用的部分 | 不纳入三个月必修的部分 |
| --- | --- | --- | --- |
| [iximiuz Labs Docker Hands-On](https://labs.iximiuz.com/roadmaps?category=containers) | 实操挑战与按需理论结合 | Namespace、镜像/rootfs、网络、排障各挑练习 | 不刷完整挑战库；平台练习可用本地等价实验替代 |
| [IIT Bombay Virtualization and Cloud Computing](https://www.cse.iitb.ac.in/~mythili/virtcc/) | 先 OS，再 CPU/内存/I/O 虚拟化，之后容器 | 第 4 讲及 PA1 纳入第 9 周 | 迁移、云存储与其他完整编程作业 |
| [Kubebuilder Book](https://book.kubebuilder.io/introduction) | API 对象、Controller 与测试的渐进方式 | Quick Start、Reconcile、状态与测试相关章节 | 不额外开发多 CRD 业务系统 |
| [Agent Sandbox Quickstart](https://github.com/kubernetes-sigs/agent-sandbox/blob/main/examples/quickstart/README.md) | 用完整生命周期形成最小闭环 | 创建、领取、执行、删除与预热池 | 暂不扩展到多租户服务、计费或完整 Agent 框架 |

这些是可参考的教学路线与项目教程，不是“照做即可拿实习”的成功率证据。它们共同支持的方法是：按依赖推进，每段都有可验证产物，用问题牵引源码阅读。

## 4. 开始前：环境与能力门槛

Windows 作为编辑和文档环境；Linux 实验优先放在专用 Ubuntu VM 或远程 Linux。WSL2 可以先跑基础实验，但 cgroup 委派、systemd、嵌套运行时及 KVM 的可用性必须现场验证。不要仅凭 Windows 已装 Docker Desktop 就假定所有实验成立。

规划配置建议：4 vCPU、8–16 GB RAM、约 40 GB 可用磁盘，单节点练习即可；这是起点而非项目官方最低配置。资源紧张就缩小并发与预热池，不急于购置机器。没有 /dev/kvm 不阻碍 runc 与 gVisor systrap 主线，先完成 KVM API 导读；若第 9 周仍无可用硬件，跳过运行实验并标注未验证。

Linux 内记录：发行版、uname -a、CPU 架构、Go 版本、Docker/containerd/runc/runsc 版本、cgroup 挂载类型、Kubernetes/kind 版本、是否在 VM 中。Go 版本跟随所选仓库 go.mod；API 和部署清单固定同一个 release/commit，镜像记录 digest。

基础自测（总计约 90 分钟）：

- 能解释进程/线程、虚拟内存、系统调用、文件描述符和锁；答不清的主题按需补课。
- 能用 ps、/proc、ss、日志定位一个启动失败的进程。
- 能写小程序等待子进程并回收退出状态；Go 不熟允许先用熟悉语言。
- 能用 Git 建分支、查看 diff、运行已有测试。

若前三项有两项明显吃力，前两周改为基础补齐，总目标降为“运行时实验 + 生命周期复现”，不保留源码优化承诺。

## 5. 12 周执行表：以交付为关卡

按每周 35 小时规划：机制与源码 8h、实现与实验 16h、测试与报告 4h、申请与面试 3h、排障缓冲 4h。每周只有 30h 时，压缩为 7+14+3+3+3h；达到 40h 时，多出的 5h 用于当前问题、Review 和复现，不新增第二个主项目。12 周到 1 月 24 日，1 月 25–31 日用于收尾与申请。

建议周一至周五每天 5h、周六 7h、周日 3h 复盘，合计 35h；也可以自行调换时段。每个工作日保留一段连续 2–3h 的实现时间。Go 学习优先级高于 Rust 加深，已有 OS 项目只提炼证据，不重做课程。

| 周与日期 | 35h 任务预算 | 本周交付与验收 |
| --- | --- | --- |
| W1 11/02–11/08 | 环境/自测 4h；Linux 实验 14h；Go 8h；笔记 3h；简历/岗位 3h；缓冲 3h | PID/UTS/Mount/Network 隔离证据；CPU/内存限制与清理；Go 起步；解释 Namespace、配额、权限边界 |
| W2 11/09–11/15 | Go 10h；OCI/runc 12h；rootfs/网络 5h；测试 2h；申请 3h；缓冲 3h | Go 并发任务含 context 取消和测试；runc create/start/state/kill/delete；解释 rootfs、PID 1 与退出状态 |
| W3 11/16–11/22 | containerd/CRI/Shim 14h；网络排障 6h；测试与图 5h；贡献候选 4h；申请 3h；缓冲 3h | 启动/退出源码路径与进程证据；Docker/Kubernetes 两入口；筛选 3 个贡献候选，不同时动手修复 |
| W4 11/23–11/29 | runsc 部署/对照 10h；gVisor 一条调用路径 10h；日志与测量 6h；报告 3h；申请 3h；缓冲 3h | 相同程序在 runc/runsc 的结果；客户调用到 Sentry 的路径；能构建或调试所选版本；构建卡住则先用官方二进制完成实验 |
| W5 11/30–12/06 | K8s/Controller 8h；主项目部署 10h；Claim/WarmPool 源码与选题 8h；记录 3h；申请 3h；缓冲 3h | 创建→执行→删除闭环；验证 RuntimeClass 和节点 handler；定一个约 20–40h 的贡献题并找到测试入口 |
| W6 12/07–12/13 | Go 驱动器 14h；失败/清理测试 7h；基线测量 5h；报告 3h；申请 3h；缓冲 3h | 驱动器支持超时、对象关联、原始数据和清理；冷/缓存/预热基线；至少一次明确失败复现 |
| W7 12/14–12/20 | 上游复现/修改 16h；回归测试 8h；基线更新 2h；说明 3h；申请 3h；缓冲 3h | 最小修复或行为测试草稿；改动与测试证据对应；范围合适则直接提交 PR，不等第 8 周 |
| W8 12/21–12/27 | PR 提交/修订 12h；项目测试 8h；并发/池耗尽实验 6h；报告 3h；申请 3h；缓冲 3h | 最迟本周形成可审阅贡献；记录池耗尽、超时与回收行为；没有缺陷就提交有价值的测试/示例 |
| W9 12/28–01/03 | KVM 导读/PA1 14h；Review/修订 8h；主项目测量 4h；笔记 3h；申请 3h；缓冲 3h | 用实验代码说明 VM/VCPU、Guest Memory、VM Exit；贡献有反馈优先处理；硬件不支持时将实验时间转回项目 |
| W10 01/04–01/10 | Kata 部署/对照 10h；主问题改进或分析 10h；Review/测试 6h；报告 3h；申请 3h；缓冲 3h | 硬件允许时运行 Kata，与 gVisor 做固定负载对照；同时报告配置与资源成本；没有优化收益也给出可信结论 |
| W11 01/11–01/17 | 项目整理/复现 10h；补证据 8h；Review 5h；面试 6h；申请 3h；缓冲 3h | README、架构图、数据、测试、5 分钟演示；按文档重跑一遍主路径；面试能解释失败与取舍 |
| W12 01/18–01/24 | 简历/材料 8h；面试 8h；贡献收尾 6h；项目归档 6h；申请 4h；缓冲 3h | 中英文项目摘要；每个技能主张对应证据；PR 状态准确；申请持续推进 |
| 收尾 01/25–01/31 | 依反馈分配 30–40h，不新增技术栈 | 核对 LFX 当期题目、资格与投入；处理面试、Review 和未完成文档 |

三个关卡：11 月底应完成 runc/runsc 实验与调用链，否则暂停 K8s 扩展；12 月底应有主项目基线和可审阅贡献，否则把 KVM/Kata 时间转回主项目；1 月中旬完成可复现报告与演示，之后优先面试与申请。

目标分层：最低完成“Go 项目 + 有效复现/测试 + 简历”；标准完成“源码路径 + 主项目基线 + 一项已提交且带测试的贡献 + KVM 实验”；进阶在证据支持下完成一次改进及 Kata 对照。PR 合并、录用不作为个人可控的必达条件。第二个 PR 只在第一项已收敛且项目完整时考虑。

若临时连续两周只能投入 15h，优先保留主项目、贡献与申请，顺延虚拟化。每周 30–40h 是学习预算，不自动代表能够满足某个企业或导师制项目的到岗与全职要求。

新增 [真实使用实践手册](Sandbox学习路线_真实使用实践.md)：W2 用 6h 体验 OpenSandbox，W5 迁移相同任务到 Kubernetes Agent Sandbox，W6 完成失败恢复与最小 Agent 工具循环。工时从对应周原预算替换，具体替换见手册。

## 6. 唯一主项目：Sandbox Lifecycle Lab

项目问题：**沙箱请求什么时候真正可执行？预热领取相对新建减少了哪一段等待？删除后资源何时真正消失？**

项目主体做 Go CLI/实验驱动器与测试，复用 Agent Sandbox 的控制器；不从零造平台。观测先用 Kubernetes 状态/事件、结构化日志、runsc 调试日志，不预设必须开发 eBPF 工具。

### 最小功能与证据

1. 创建 Sandbox 或 Claim，等待约定的就绪条件，执行一条固定命令，记录失败与退出状态。
2. 用 context 设置整个请求的超时；记录超时后的对象状态，并清理自己创建的实验资源。
3. 按 UID/标签关联 Claim、Sandbox、Pod，记录删除请求与实际消失的时间。以所选版本的 OwnerReference/finalizer 行为为准，不假定删除 Claim 必然立即删除全部底层资源。
4. 记录 Kubernetes 对象期望的 RuntimeClass 与节点实际运行时证据；另做 runc/runsc 小程序对照。
5. 至少测试正常流程、重复观测/重试、等待超时、执行失败、删除与清理。使用实验产生的可控失败，不运行真实恶意样本。

优先贡献候选：状态等待或超时测试、删除清理行为回归测试、Claim/WarmPool 边界条件。仅在复现与维护者反馈支持后才称为 Bug；没有缺陷也可以贡献有价值的测试或示例。先读 [CONTRIBUTING](https://github.com/kubernetes-sigs/agent-sandbox/blob/main/CONTRIBUTING.md)、[开发指南](https://github.com/kubernetes-sigs/agent-sandbox/blob/main/docs/development.md)、[测试指南](https://github.com/kubernetes-sigs/agent-sandbox/blob/main/docs/testing.md)，以目标 commit 的要求执行 CLA、格式检查及对应测试。

### 测量协议

比较三个阶段：新建且镜像未缓存；新建且镜像已缓存；预热池库存充足时领取。最后一组与镜像已缓存的新建比较，才较容易分离预热收益。池耗尽单独统计，不混入充足库存数据。

- T0：客户端发请求前的单调时钟；T1：创建 API 返回；T2：客户端观测到约定 Ready；T3：首条固定命令成功；T4：删除请求；T5：关联资源确认消失。
- 报告端到端 T3−T0、API T1−T0、观测就绪 T2−T0、清理 T5−T4。轮询频率影响 T2，必须记录；控制器日志用于辅助解释，不把跨机器墙钟差直接视为精准阶段耗时。
- 单节点、同镜像 digest、同资源配额、同运行时、同负载；先串行，后并发 5，再决定是否测 10。每组至少 30 次用于探索，尾延迟稳定性需要更多样本；不靠 30 个点给出强 p99 结论。
- CSV 保留每一次，包括超时与错误；报告样本量、成功率、p50/p95、超时数与失败分类。不得只统计成功样本却不说明排除情况。
- 性能测量关闭高开销 debug/strace；调试另跑。预热不是免费加速，同时报告空闲池资源成本。注明内存指标来自 cgroup、进程还是 Pod，避免混用 RSS 与总占用。
- 没有优化成功也可以交付可信报告：指出瓶颈、反例与尚未验证的假设。公开教程中的延迟数字不作为自己机器的验收目标。

建议仓库目录：cmd/（驱动器）、internal/（生命周期与记录）、experiments/（脚本）、manifests/（固定版本配置）、tests/、results/raw/、docs/。README 写清前提、版本、启动、运行、预期证据、清理和已知限制。必须能复现默认路径，再做展示美化。

## 7. 第一周：可直接照做的 35 小时

| 时段 | 用时 | 操作与交付 |
| --- | --- | --- |
| 周一 | 5h | 环境/基础自测 4h；Linux Namespace 导读 1h；产出 environment.md |
| 周二 | 5h | PID/UTS/Mount 实验 4h；Go 起步 1h；保存两侧输出与退出步骤 |
| 周三 | 5h | cgroup CPU/内存限制 4h；Go 1h；解释配额与隔离差异，负载限定在实验 scope |
| 周四 | 5h | Network Namespace/veth/路由实验 3h；Go 2h；验证连通与清理，先不扩展复杂 CNI |
| 周五 | 5h | Capabilities/seccomp 最小对照 2h；Go 3h；记录允许/拒绝操作及错误，不深入内核实现 |
| 周六 | 7h | Go 1h；已有 OS 项目梳理/岗位筛选 3h；笔记与实验脚本整理 3h |
| 周日 | 3h | 排障与复盘缓冲；确定第 2 周 runc/rootfs 与 Go 测试任务 |

30h 版本：Go 少 1h、Linux 扩展少 2h、报告少 1h、缓冲少 1h；40h 版本：增加 Go 测试 2h、网络复现 2h、面试表达 1h。第一周不要求 runc、containerd、runsc 全部跑通。

以下命令仅为专用 Linux 实验环境的起步示例；本次审查没有在你的 Windows 主机上安装或运行这些实验。

```bash
uname -a
cat /etc/os-release
stat -fc %T /sys/fs/cgroup
cat /sys/fs/cgroup/cgroup.controllers
readlink /proc/self/ns/pid
sudo unshare --uts --pid --fork --mount-proc sh
# 在新 shell 内执行；完成后 exit
hostname sandbox-lab
hostname
ps -ef
exit
# 回到原 shell 后检查 hostname、ps，比较差异
```

若实验 Linux 使用 systemd，可在一个终端用临时 scope 运行短时 CPU 负载：

```bash
sudo systemd-run --scope --unit=sandbox-cpu-lab \
  -p CPUQuota=25% timeout 20s sh -c 'while :; do :; done'
```

负载运行期间，在另一个终端记录 ControlGroup 并查看对应 cpu.max：

```bash
systemctl show sandbox-cpu-lab.scope -p ControlGroup
# 把上条输出的 ControlGroup 路径接在 /sys/fs/cgroup 后，再读取 cpu.max
```

验收要解释：CPUQuota 的含义、cpu.max 的 quota/period、CPU 限流为何不是 Namespace 隔离。没有 systemd 或 cgroup 控制器不支持时先记录环境限制，换专用 VM 完成；不要在宿主根 cgroup 下随意改全局限制。下一周再做 runc bundle/rootfs，避免第一周同时排查四套工具。

## 8. 申请路径与贡献节奏

从第 1 周开始，每周固定约 3 小时用于岗位筛选、投递和面试表达，后两周适当增加。岗位筛选看实际职责与条件，不只看公司名：Linux/Go、资源生命周期、容器/虚拟化、性能排障是否有重合；同时核对城市、到岗日期、每周天数、持续月份、导师与课业安排。原文列出的公司属于跟踪名单，本审查未把任何一家标注为“已确认开放对口实习”。

11 月：用已有 OS 项目 + 新实验做一页简历，每周筛选约 3 个岗位，尝试 1–2 个匹配申请。12 月：加入项目 demo、源码路径与复现证据，每周 2–3 个定向申请。1 月：围绕反馈、PR 状态与实验结果修改材料，避免仅增加投递数量。

技术简历使用“问题—实现—验证”：例如“编写 Go 驱动器测量 Claim 到首条命令成功的延迟，固定镜像与节点，比较预热和非预热，记录 n 次样本与失败分类”。数据产生前不填写百分比；未合并写 submitted/open，不写 merged。

开源联系内容可用：目标 commit、复现步骤、预期/实际行为、相关测试位置、准备尝试的最小改动、预计时间。先查是否重复或已有人认领，再通过项目公开贡献流程沟通；不要广泛群发求带。本次仅准备指南，没有代发消息或申请。

LFX：1 月按当期 proposals 查匹配项目；2 月按官方申请入口与资格提交。原计划的全职要求必须先与学校安排匹配。2027 OSPP/GSoC 的具体日期在本次可读取官方页面中未获确认，不套用往年时间。[OSPP 官网](https://summer-ospp.ac.cn/)；[GSoC 官网](https://summerofcode.withgoogle.com/)。不把开源导师制等同于企业劳动实习，是否满足学校实习认定要单独确认。

## 9. 精简参考资料：按顺序使用

| 顺序 | 资料 | 读到哪里就停 | 对应交付 |
| --- | --- | --- | --- |
| 1 | [namespaces(7)](https://man7.org/linux/man-pages/man7/namespaces.7.html) | 类型与实验涉及的语义 | 两种隔离视图证据 |
| 2 | [cgroup v2](https://docs.kernel.org/admin-guide/cgroup-v2.html) | 层级、委派、CPU/内存控制器 | 配额实验，不通读全部 |
| 3 | [A Tour of Go](https://go.dev/tour/)；[Race Detector](https://go.dev/doc/articles/race_detector) | 基础、并发、测试相关内容 | 可取消任务与针对性测试 |
| 4 | [OCI 生命周期](https://github.com/opencontainers/runtime-spec/blob/main/runtime.md)；[runc](https://github.com/opencontainers/runc) | bundle、config、状态与生命周期 | OCI 启动记录 |
| 5 | [containerd Runtime v2](https://github.com/containerd/containerd/blob/main/docs/runtime-v2.md) | Shim/task 的创建与退出 | 调用链与进程快照 |
| 6 | [gVisor Docker Quickstart](https://gvisor.dev/docs/user_guide/quick_start/docker/)；[平台](https://gvisor.dev/docs/architecture_guide/platforms/)；[调试](https://gvisor.dev/docs/user_guide/debugging/) | 运行验证、systrap、系统调用日志 | runc/runsc 对照 |
| 7 | [RuntimeClass](https://kubernetes.io/docs/concepts/containers/runtime-class/)；[Kubebuilder](https://book.kubebuilder.io/introduction) | handler、Reconcile、对象所有权与测试 | 源码时序图 |
| 8 | [Agent Sandbox 仓库](https://github.com/kubernetes-sigs/agent-sandbox)；[Quickstart](https://github.com/kubernetes-sigs/agent-sandbox/blob/main/examples/quickstart/README.md) | 固定版本的安装、生命周期与 WarmPool | 主项目 |
| 9 第 9 周 | [IITB 课程](https://www.cse.iitb.ac.in/~mythili/virtcc/)；[PA1](https://www.cse.iitb.ac.in/~mythili/virtcc/pa/pa1.html) | KVM 创建 VM/VCPU、内存与退出 | PA1 代码与 VM Exit 解释；硬件不支持则明确记录 |
| 申请 | [CNCF 2027 春季](https://github.com/cncf/mentoring/blob/main/programs/lfx-mentorship/2027/01-Mar-May/README.md) | 时间、当期项目、资格与投入 | 申请材料与时间核对 |

所有在线 main/master 与官方文档都可能更新。开做每段时在 environment.md 写下实际版本与访问日期；若教程与固定 commit 不一致，以该 commit 的 API、样例和测试为准。

## 10. 最终验收

- 能结合实验解释 Namespace、cgroup、Capabilities/seccomp、OCI 与 Shim；能画出 Docker 与 Kubernetes 两条入口。
- 仓库里有可执行的主路径、配置版本、原始数据、测试与清理步骤。
- 对一个 Claim/WarmPool 行为给出源码位置、复现和测试；可有 PR，也可有尚未合并的有效贡献。
- 演示能回答：为什么选这个就绪定义、预热成本是什么、资源怎么回收、实际用了哪个 runtime、测量有哪些误差。
- 简历与申请表完整，每个技能主张有证据；面试机会作为外部结果记录，不用它替代学习验收。



