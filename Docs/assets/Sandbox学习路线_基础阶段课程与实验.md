# 基础阶段课程与实验手册：前四周，每周 35h

适用：已有 xv6/rCore 等 OS 编程基础，转向 Container Runtime / Agent Sandbox。资料核对日期：2026-11-02。配套：[完整路线](Sandbox学习路线_审查与执行指南.md)、[执行看板](Sandbox学习路线_执行看板.md)。

本手册取代主指南前四周的概括性任务。顺序是“课程讲解建立模型 → 教程带做 → 官方文档核对语义 → 独立重做”，每周 35h，其中约 29h 学习实验、3h 申请整理、3h 缓冲。以下时间均是包含笔记、练习和排障的预算，不是视频原始时长。课程章节名称与链接是公开来源；实验编号、日期及验收是本计划的设计。

## 一、具体采用哪些公开课程与 roadmap

| 资料与定位 | 本计划具体使用 | 暂时跳过 | 为什么选它 |
| --- | --- | --- | --- |
| [IIT Bombay CS695：Virtualization and Cloud Computing](https://www.cse.iitb.ac.in/~mythili/virtcc/)：视频课程 | W1 第 11 讲 Containers；需要补 OS 时选第 2 讲；W9 回到第 3–4 讲与 PA1 | 前四周不顺序看完整课程，不做迁移实验 | 有教师讲解、幻灯片与编程作业，适合已有 OS 基础者 |
| [Go 官方 A Tour of Go](https://go.dev/tour/list)：交互课程 | W1 Basics；W2 Methods and interfaces、Concurrency，泛型先略读 | 暂不钻编译器、GC 和调度器源码 | 每段可运行，适合从 Rust/C 转 Go |
| [iximiuz Docker The Hands-On Way](https://labs.iximiuz.com/roadmaps?category=containers)：实操 roadmap | 取容器运行、文件系统、网络相关练习；以下两篇教程作为明确主入口 | 不按完成全部 challenge 数量考核 | 把理论和操作组合起来，适合验证“我会不会做” |
| [roadmap.sh Docker](https://roadmap.sh/docker)、[Go Developer](https://roadmap.sh/golang)：知识检查表 | 每周结束核对是否遗漏基本主题 | 不把图中所有节点都变成三个月任务 | 适合查漏；它们是社区路线，不能替代内核/运行时规范 |
| [MIT Missing Semester：Debugging and Profiling（2020）](https://missing.csail.mit.edu/2020/debugging-profiling/)：工具补课 | W3 读日志、资源观察、网络连接定位相关内容；选择端口占用与资源限制练习 | 跳过 Python 专用 profiling 作业 | 让排障有方法；工具参数仍以当前系统手册为准 |
| [OSTEP 作者官网](https://pages.cs.wisc.edu/~remzi/OSTEP/)：OS 补缺教材 | 只在 fork/exec/wait、锁、地址空间解释不清时使用；见后面的补课规则 | 不从头通读 | 避免重复已有系统课程 |

**资源使用规则：**每个主题只保留一个讲解入口，搭配官方参考。平台云实验环境或部分挑战可能要求账户/付费，本计划不要求购买；使用可读取教程，在自己的 Linux VM 完成等价实验即可。英语阅读慢时可以先用字幕或翻译理解，再以英文术语和官方接口核对。

**时效处理：**CS695 与 Missing Semester 是公开旧课，机制仍适合作为讲解，但旧课中的 cgroup 示例必须对照 v2 文档；gVisor 使用当前平台指南，不沿用 ptrace 默认平台；containerd 安装和配置按选定版本走，不混用 1.x/2.x 教程。这里没有假定存在一门 2026 年新课能完整覆盖 Agent Sandbox。

## 二、W1：Linux 容器机制 + Go 起步（11/02–11/08）

### 学习材料与范围

**L1：CS695 第 11 讲。**先看 [视频：Containers](https://www.youtube.com/watch?v=4BG-hE72r_I)，配合 [20 页幻灯片](https://www.cse.iitb.ac.in/~mythili/virtcc/slides_pdf/11-containers.pdf)。预算 2h：画出进程、Namespace、资源控制与 Runtime 的关系；视频不用反复刷，遇到具体疑问再回看。

**L2：Namespace 官方语义。**读 [namespaces(7)](https://man7.org/linux/man-pages/man7/namespaces.7.html) 的 DESCRIPTION、Namespace 类型、/proc/pid/ns 相关部分。随后对照主指南的 unshare 起步命令，分别验证 PID 和 UTS，预算 3h。不要一上来把所有 flags 塞进一个命令，导致不知道是哪层生效。

**L3：文件系统带做。**读 [How Container Filesystem Works](https://labs.iximiuz.com/tutorials/container-filesystem-from-scratch) 的 Mount Namespace、Mount Propagation、rootfs/pivot_root 以及 /proc 相关小节；本周只验证挂载视图和 /proc，完整 rootfs 放 W2。预算 3h。

**L4：cgroup v2 官方参考。**读 [内核文档](https://docs.kernel.org/admin-guide/cgroup-v2.html) 中层级/控制器、CPU、Memory 相关段落，查 cpu.max、cpu.stat、memory.max、memory.events。预算 3h，包含主指南的 systemd scope CPU 实验；内存实验使用同类独立 scope 和有界内存申请程序，保留 OOM 计数/退出状态。

**L5：权限与系统调用限制。**查 [capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html) 的概述及 CAP_SYS_ADMIN、CAP_NET_ADMIN；查 [seccomp(2)](https://man7.org/linux/man-pages/man2/seccomp.2.html) 的 filter、no_new_privs 与返回动作。预算 2h，只做概念与配置对应，不要求本周手写完整 BPF filter；实际 deny 对照安排 W2 的 OCI bundle。

**G1：Go 基础。**在 [A Tour of Go](https://go.dev/tour/list) 中完成 packages/functions/variables、flow control、pointers/structs/slices/maps，动手做 Loops and Functions、Slices、Maps 等练习。预算 8h；不把“看懂”替代在本地建 module、编译和改错。

### 本周实验与工时

| 任务 | 工时 | 操作与验收 |
| --- | --- | --- |
| 环境与 OS 自测 | 4h | environment.md 记录版本；能用 ps 和 /proc 解释父子进程 |
| L1–L5 | 13h | 保存 PID/UTS/Mount 与 cgroup 证据；说明每项能限制什么 |
| G1 | 8h | 完成基础练习，写一个统计输入词频的小 CLI |
| 独立重做与笔记 | 4h | 不照抄教程重做两个实验；每个写“操作、预期、实际、清理” |
| 简历/岗位筛选 | 3h | 整理已有 OS 代码证据，筛选匹配岗位 |
| 排障缓冲 | 3h | 环境问题优先；不足则顺延非核心练习 |

Network Namespace 完整带做移到 W3；W1 仅建立它与其他 Namespace 并列的概念。这样避免第一周同时深入网络、Go 和权限机制。

本周结束的具体证据：experiments/01-namespaces.md、02-cgroup.md、cmd/wordcount/、docs/environment.md。能解释“为什么新 PID Namespace 中 ps 的输出还取决于 /proc 挂载”，再进入 W2。

实践补充：W2 加入 [OpenSandbox 真实任务体验（6h）](Sandbox学习路线_真实使用实践.md)，替换 rootfs 扩展 3h、OCI 深读 2h、整理 1h；保留 Go 与 runc 核心实验。W5–W6 再迁移到 Kubernetes Agent Sandbox。

## 三、W2：Go 并发工程 + OCI/runc（11/09–11/15）

### G2：Go 从语法走到可测试任务执行器（10h）

1. 在 [Tour](https://go.dev/tour/list) 完成 Methods and interfaces 与 [Concurrency](https://go.dev/tour/concurrency/1)，重点 goroutine/channel/select/mutex，预算 4h。选做 Equivalent Binary Trees；Web Crawler 不作为必做。
2. 读 [Go Concurrency Patterns: Context](https://go.dev/blog/context) 的取消/截止时间传播，预算 1h；读 [Pipelines and cancellation](https://go.dev/blog/pipelines) 的发送、接收与提前退出示例，预算 1h。两篇是经典文章，当前 API 签名以标准库为准。
3. 做 [Add a test](https://go.dev/doc/tutorial/add-a-test)，查 [Race Detector](https://go.dev/doc/articles/race_detector)，再查 [os/exec](https://pkg.go.dev/os/exec) 的 CommandContext、Start、Wait、ExitError，预算 1h。
4. 用余下 3h 写 4-worker 的短命令执行器：接收固定任务，记录 stdout/退出码，支持 context 超时。测试正常退出、非零退出、取消；运行 go test 和适用环境下的 go test -race。只处理直接子进程，明确记录暂未实现进程树整体清理。

### R1：OCI 阅读与 runc 带做（12h）

按顺序读与做：

- [runc README](https://github.com/opencontainers/runc) 的 Creating an OCI bundle、Running containers 等使用部分，先走通官方示例，预算 4h。rootfs 使用 README 提供的方法准备，镜像/架构匹配；不要只生成 config.json 就认为 bundle 完整。
- [OCI runtime.md](https://github.com/opencontainers/runtime-spec/blob/main/runtime.md) 的状态与生命周期，再查 [config-linux.md](https://github.com/opencontainers/runtime-spec/blob/main/config-linux.md) 中 namespaces、resources、seccomp 的相关字段，预算 3h。目标是找到具体字段，不背完整规范。
- 本地实验预算 5h：独立执行 create → state → start → state → kill → delete；在每步保存状态与进程树。将 resources、capabilities 或 seccomp 中一项配置改变，预测结果，再用最小程序验证。seccomp 可选一个目标程序明确使用且非启动必需的调用，返回 EPERM，并保留规则与调用错误的证据。

### F1：rootfs 补全（5h）

回到 [文件系统教程](https://labs.iximiuz.com/tutorials/container-filesystem-from-scratch) 的 pivot_root、/proc、完整创建示例；理解 /dev、/sys 的职责即可，先不做全部 bonus。手工路径与 runc 路径各跑一次，指出 runc 代替你完成了哪些步骤。

余下：测试整理 2h、申请 3h、缓冲 3h，共 35h。

本周验收：任务执行器能测试；保存完整 OCI bundle（rootfs 可通过脚本重新生成，不提交大镜像）与生命周期记录；解释 create 与 start 的差别、PID 1/退出状态、资源配置如何映射 cgroup。不会因为视频看完就直接进入源码通读。

## 四、W3：containerd/CRI/Shim + 单机容器网络（11/16–11/22）

### C1：官方文档主线（14h）

先读 [containerd Getting Started](https://github.com/containerd/containerd/blob/main/docs/getting-started.md) 并安装/检查相应组件，预算 3h；再读 [Runtime v2](https://github.com/containerd/containerd/blob/main/docs/runtime-v2.md) 中 Shim、task 生命周期与运行时选择，预算 3h。软件版本和发行版安装服务方式不同，实际命令按所选版本文档，不把网页 main 的配置直接套给旧版本。

实验 4h：拉取固定镜像，创建/启动/退出一个 task；对照 ctr 的 containers 与 tasks 相关 help，说明元数据对象与运行进程的区别。结合 ps、/proc、日志记录 containerd、Shim、客户进程；对比 runc 启动前后的短暂进程。画 Docker 与 kubelet 两条路径，Kubernetes 入口本周只理解 CRI 分层，不提前部署完整集群。

源码定位 4h：在固定 commit 检索 shim/task 入口，从创建请求到 Shim 管理只读一条路径，用函数名和文件路径注释自己的图。文件位置以本地版本为准，使用 rg 查符号，不按旧博客的行号逐页读。

### N1：网络带做（6h）

使用 [How Container Networking Works: Building a Bridge Network From Scratch](https://labs.iximiuz.com/tutorials/container-networking-from-scratch)。依次做 netns、veth、bridge、路由，预算 4h；再用 2h 理解 forwarding/NAT/port publishing，时间不足时后半部分只读并记录待实验。

独立验证：两个 Namespace 间连通；关闭某个自建 veth 的 link 后预测并观察失败；恢复后解释所走接口与路由。对照 ip addr、ip route、bridge 和 ss 输出，结束后清理本次创建的对象。只在专用实验 VM 操作教程中的转发和防火墙设置。

### T1：排障课与本周收尾（15h）

- [Missing Semester Debugging and Profiling](https://missing.csail.mit.edu/2020/debugging-profiling/)：2h，选择日志、系统资源与网络连接定位部分；做端口占用定位练习，不做全部 Python 作业。
- 调用链图、网络拓扑和日志整理：3h。
- 浏览目标项目已有测试与 Issue，筛 3 个贡献候选：4h。
- 申请 3h；缓冲 3h。

本周验收：能用自己的进程和日志说明“谁创建客户进程、谁持续管理、退出后谁负责什么”；能解释同网段 veth/bridge 连通与访问外网所需条件的差别。深入 CNI、kube-proxy、Service 网络放到后续具体问题中。

## 五、W4：gVisor 架构、运行与一条源码路径（11/23–11/29）

### V1：官方文档就是本周主教材（10h）

依次使用：

1. [Docker Quickstart](https://gvisor.dev/docs/user_guide/quick_start/docker/)：安装、注册 runtime、显式选择 runsc 并验证，4h 含实验。安装命令按架构与当前文档执行。
2. [Introduction to gVisor security](https://gvisor.dev/docs/architecture_guide/intro/)：理解 Sentry、隔离边界与组件职责，2h，画图而非背安全结论。
3. [Platform Guide](https://gvisor.dev/docs/architecture_guide/platforms/)：区分 systrap/KVM，1h。VM 环境优先验证 systrap，不为本周实验强求嵌套 KVM。
4. [Debugging](https://gvisor.dev/docs/user_guide/debugging/)：开启客户系统调用日志，排查一次启动或调用问题，3h；基准测试前关闭 debug/strace。

### V2：固定一条系统调用路径（10h）

选择 getpid 或 getppid，先运行小程序、收集 runsc 客户日志。再从 [gVisor 的 Linux 系统调用实现目录](https://github.com/google/gvisor/tree/master/pkg/sentry/syscalls/linux) 出发，在自己的固定 commit 中检索 Getpid/Getppid 与 syscall table。文件会变动，下面是本地检索示例，不是假定某个固定文件存在：

```bash
rg -n 'func (Getpid|Getppid)|Getpid|Getppid' pkg/sentry
rg -n 'getpid|getppid' pkg/sentry/syscalls
```

时间分配：定位入口与表 3h，解释返回值来自哪个 task/PID 视图 3h，关联日志与源码写说明 2h，复查或尝试构建 2h。基础阶段不要求读完 systrap 切换、内存管理或 Netstack。以“能够指出调度入口、实现和返回值来源”为准，不把全链单步调试设为强制门槛。

### V3：runc/runsc 对照实验（6h）

同镜像、同输入做三组小负载：打印 PID/父 PID；读写临时文件并核对内容；发起本地 HTTP 请求并核对结果。分别记录成功/错误、客户日志与宿主进程视图。程序简单到可以手工确认行为；不把不同运行时的宿主 PID、客户 PID 直接混为一个对象。

报告写清配置、可观察差异和解释；时间只作探索数据，不在调试日志开启时比较性能。不要为了“演示差异”预先假定某个正常程序必然在 gVisor 失败。

剩余：报告与源码图 3h、申请 3h、缓冲 3h，共 35h。

本周验收：能实际证明选择了 runsc；有一条系统调用的源码说明；能区分客户调用、Sentry 工作与宿主调用。W4 结束时才开始下一阶段的 Kubernetes/Agent Sandbox 主项目。

## 六、如果 OS 基础不够，具体补什么

从 [OSTEP 免费章节入口](https://pages.cs.wisc.edu/~remzi/OSTEP/) 查以下章节标题，英文版章节名优先于不同翻译版本的编号：

| 自测困难 | 补读章节 | 配套小练习 | 预算与取舍 |
| --- | --- | --- | --- |
| fork/exec/wait、父子进程不清 | Processes；Process API | 改一个 fork/exec/wait 程序，解释输出与回收 | 3–4h，替换 W1 的部分 Go 练习，Go 顺延 |
| goroutine 并发实验出现竞态而说不清 | Concurrency: An Introduction；Locks；Condition Variables | 先复现共享计数错误，再用同步修正 | 4–6h，替换 W2 的权限扩展实验 |
| 地址空间与进程内存混淆 | The Abstraction: Address Spaces；Address Translation | 对照两个进程的地址视图，用自己的话解释 | 2–3h，使用缓冲，不立即重学全部分页 |

若以上三项都需要补，基础阶段延长 1–2 周，主项目与虚拟化对应顺延；此前“第 8 周交 PR”是预算目标，不是已有能力不足时仍必须守住的期限。

## 七、30/35/40h 如何执行与判断进度

35h 是上述课程和实验的完整基准。30h 时每周减 2h 扩展阅读、2h 非核心实验、1h 报告细化；保留主实验、Go 和原始证据。40h 时将多出的 5h 用于 Go 薄弱点、独立重做和故障定位，不增加课程数量。

每次学习采用：先写一个要回答的问题 → 看指定章节 → 关闭教程独立做最小实验 → 留输出 → 写三句话解释机制。找不到问题对应的章节时才换资料。

第 1 周末检查实际用时：如果 13h 的 Linux 单元严重超时，优先完成 PID/UTS 和 CPU 配额，其余移到 W2，不挤掉全部 Go；第 2 周末仍不能自己写取消与测试，就少读 containerd 源码，先补程序；第 4 周仍在运行时安装排障，就保留可复现诊断，推迟 Kubernetes。进度看独立操作与解释能力，不看视频播放完成比例。

## 八、今天的具体学习顺序（5h）

1. 1h：确定 Linux 环境，记录内核、架构、cgroup 与工具版本。
2. 1h：OS 自测；解释 fork/exec/wait、锁与地址空间，决定是否用第六节补课。
3. 1.5h：开始 CS695 第 11 讲视频与幻灯片，边看边画容器机制图；未看完计入后续 L1 时间。
4. 1h：读 namespaces(7) 对应段落，完成主指南里的 PID/UTS 起步实验。
5. 0.5h：保存命令、输出、问题与清理步骤，列出明天要验证的一个假设。

这 5h 计入 W1 的 35h，不额外叠加工时。先做完这段，再判断环境是否适合继续。后面的精确工时应根据第一周的实际速度调整。

