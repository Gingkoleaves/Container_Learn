# Linux Control Group v2（cgroup v2）学习文档

> 原文依据：[Linux Kernel Documentation - Control Group v2](https://docs.kernel.org/admin-guide/cgroup-v2.html)（Author: Tejun Heo，内核权威规范文档）
>
> 本文目标：将内核官方文档整理为**符合人类阅读直觉、脉络清晰、可直接用于容器底层学习与实验查证**的中文学习指南，保留所有核心语义、接口文件、数值约定与设计动机。

---

## 一、全局心智模型：一句话看懂 cgroup v2

### 1.1 什么是 cgroup？它解决什么问题？

在容器技术中，**Namespace 解决“能看见什么”（隔离视图）**，而 **cgroup（Control Group，注意规范中永远全小写）解决“能用多少资源”（资源计量与限制）**。

从内核视角来看，cgroup 由两部分构成：
- **cgroup Core（核心层）**：负责把系统中的进程组织成一棵**层级树（Hierarchy）**。
- **cgroup Controllers（控制器）**：沿着这棵树对某类特定资源（CPU、内存、IO、PID 数量等）进行**按层级分配、限制和统计**（也有少数工具型控制器不直接分资源，如 `perf_event`）。

### 1.2 必须记住的 4 条底层铁律

1. **单棵统一树（Single Unified Hierarchy）**：与 v1 允许多个控制器各自建树不同，cgroup v2 全局**只有一棵树**，系统中的每个进程**有且仅属于树上的某一个 cgroup**。
2. **默认进程粒度**：同一个进程的所有线程默认属于同一个 cgroup；`fork` 创建子进程时，子进程自动继承父进程当前的 cgroup。
3. **迁移不影响已有后代**：把进程 A 迁移到另一个 cgroup，**不会**影响 A 之前已经创建的子孙进程。
4. **层级只严不松（单调收紧）**：如果父 cgroup 启用了某个控制器，它的行为覆盖所有子孙节点；子 cgroup 设置的限制**只能比祖先更严格，绝不能突破祖先设定的上限**。

---

## 二、Core 核心机制：组织进程与控制器规则

### 2.1 挂载与系统选项

挂载 cgroup v2 文件系统（magic number 为 `0x63677270`，即 `"cgrp"`）：

```bash
mount -t cgroup2 none /sys/fs/cgroup
```

- **与 v1 混用规则**：内核中所有支持 v2 且尚未绑定到 v1 层级的控制器，都会自动出现在 v2 根目录。如果想在启动时强制阻止 systemd/旧软件把控制器劫持到 v1，可用内核启动参数：`cgroup_no_v1=all`（或指定控制器名）。生产环境不建议运行中动态在 v1/v2 之间迁移控制器。
- **关键挂载选项（Mount Options）**：

| 挂载选项 | 作用说明 | 备注 |
| --- | --- | --- |
| `nsdelegate` | 将 cgroup namespace 边界自动视为**委派边界** | 系统级选项，仅在 init namespace 挂载/重挂生效 |
| `favordynmods` | 加速动态修改（频繁迁移任务、开关控制器） | 代价是 `fork`/`exit` 等热路径开销变大；静态模式（先建组开控制器再 `CLONE_INTO_CGROUP`）不受影响 |
| `memory_localevents` | `memory.events` 只统计当前 cgroup 本地事件，不聚合子树 | 兼容旧行为；默认是聚合整个子树 |
| `memory_recursiveprot` | 将 `memory.min` / `memory.low` 递归保护整个子树，无需手动向叶节点逐层透传 | 允许子树内部自由竞争、子树之间受保护 |
| `memory_hugetlb_accounting` | 将 HugeTLB 页使用量计入 `memory.current` 参与内存统计与保护 | 默认关闭；失败时触发 `SIGBUS` |
| `pids_localevents` | 让 `pids.events` 的 `max` 只统计当前组内的局部 fork 失败 | 默认会聚合整棵子树的超限事件 |

---

### 2.2 进程与线程的组织方式

#### 1）常规模式：进程（Domain）
- **建组与删组**：`mkdir $CGROUP_NAME` 创建子 cgroup；当子组**既没有子目录也没有活进程**时可用 `rmdir` 删除（只剩 zombie 进程也算空，可删）。
- **查看与迁移（`cgroup.procs`）**：
  - 读：每行一个 PID，**不保证有序**，且同一 PID 在迁移或复用时可能重复出现。
  - 写：写入一个 PID 即可迁移整个进程（**每次 `write(2)` 只能迁一个进程**；写入任意线程的 PID 都会把整个进程的所有线程一起迁走）。
  - 注意：zombie 进程不会出现在 `cgroup.procs` 中，无法被迁移，直到被父进程 reap 之前仍关联在原组。
- **查看进程所属组（`/proc/$PID/cgroup`）**：
  - cgroup v2 的格式永远是：`0::$PATH`（例如 `0::/test-cgroup/test-cgroup-nested`）。
  - 若僵尸进程所在目录已被删除，路径后会追加 ` (deleted)`。

#### 2）线程模式（Thread Mode）
虽然默认粒度是“进程”，但部分场景（如同一进程内不同线程池需要不同 CPU 配额）需要线程级控制。v2 通过**局部线程子树（Threaded Subtree）**优雅地解决了这个问题：

- **两类控制器**：
  - **Threaded controllers**（支持线程粒度）：目前只有 4 个 —— `cpu`、`cpuset`、`perf_event`、`pids`。
  - **Domain controllers**（仅支持进程/资源域粒度）：如 `memory`、`io` 等（因为内存页归属整个进程地址空间，无法按线程拆分）。
- **核心概念**：
  - 向非 root cgroup 的 `cgroup.type` 写入 `"threaded"`（**单向操作，不可逆**），该组即加入其父级的资源域。
  - 线程子树往上追溯到的**最近一个非 threaded 的祖先**，称为 **Threaded Domain（或 Thread Root）**。整个线程子树中所有进程级、非线程绑定的资源消耗（如内存）都归属于这个 Thread Root。
- **`cgroup.type` 的四种状态**：
  - `domain`：正常的域 cgroup（新建默认状态）。
  - `domain threaded`：正在充当某个线程子树根节点的域 cgroup。
  - `domain invalid`：拓扑非法状态（例如父节点是 `threaded`，子节点刚 `mkdir` 出来是 `domain`，此时既不能放进程也不能开控制器，必须先把它改成 `threaded`；操作会报错 `EOPNOTSUPP`）。
  - `threaded`：线程子树内的成员节点。
- **`cgroup.threads` vs `cgroup.procs`**：
  - `cgroup.threads` 读写 TID，**只能在同一个 Threaded Domain 内部**迁移线程。
  - 在 `threaded` 节点里读 `cgroup.procs` 会报 `EOPNOTSUPP`（因为进程归属于 Thread Root），但写入 PID 仍可把整组线程迁过来。

---

### 2.3 控制器的启用与两大“结构铁律”（最常见踩坑点）

新手操作 `/sys/fs/cgroup` 时常遇到写 `cgroup.subtree_control` 报 `EBUSY` 或 `ENOENT`，几乎全是因为下面两个机制：

#### 1）接口文件归“父节点”管
- `cgroup.controllers`（只读）：列出当前节点**可用的**控制器（由内核支持且父节点已分配下来）。
- `cgroup.subtree_control`（读写）：默认空，写入 `"+cpu +memory -io"` 表示**开启/关闭对直接子 cgroup 的资源控制**（原子操作：要么全成功要么全失败；同一控制器多次出现以最后一个为准）。
- **关键理解**：在节点 A 的 `cgroup.subtree_control` 中写入 `+cpu`，会在 **A 的子目录 B、C 中**生成 `cpu.*` 文件，而不是在 A 自己目录里生成！也就是说：**控制文件（非 `cgroup.` 开头）属于父节点管理下级的旋钮，不属于节点自己**。

#### 2）约束一：Top-down Constraint（自顶向下约束）
- 父节点自己没有在 `cgroup.subtree_control` 开启某个控制器，子节点就不可能开启它（不会出现在子节点的 `cgroup.controllers` 中）。
- 只要还有任何子节点开启着该控制器，父节点就不能关闭它。

#### 3）约束二：No Internal Process Constraint（无内部进程约束）
- **规则**：非 root 的 domain cgroup，**只有当自己内部没有任何进程时**，才能在自己的 `cgroup.subtree_control` 中启用 domain 控制器。
- **为什么要这样设计？**
  保证在开启了域控制器的层级范围内，**进程永远只存在于叶子节点**，彻底消除 v1 中“父节点的内部进程”与“子 cgroup”互相抢资源却不知如何按比例结算的难题。
- **实操影响**：想在一个已有进程的目录里建子组并做资源限制，必须先 `mkdir child`，**先把当前组的进程全迁进子目录，然后才能往当前组的 `cgroup.subtree_control` 写入 `+cpu +memory`**。（root cgroup 和 `threaded` 子树豁免此限制。）

```text
正确结构（开启域控制器前，进程必须下沉到叶节点）：
  parent (subtree_control: +cpu +memory, procs: 空)
   ├── child_a (procs: PID 101, 102)
   └── child_b (procs: PID 103)
```

---

### 2.4 委派（Delegation）与防逃逸

容器运行时或 systemd 常需要把一棵子树的控制权“下放”给普通用户或容器内部，同时保证对方不能突破上级限制或跨树拉人：

1. **两种委派方式**：
   - **基于权限的委派**：把目录以及其中的 `cgroup.procs`、`cgroup.threads`、`cgroup.subtree_control` 写权限授予非特权用户（不授予父级下发的 `cpu.*`、`memory.*` 等限制文件的写权限）。
   - **基于命名空间的委派（`nsdelegate`）**：创建 cgroup namespace 时自动以 namespace root 为委派边界（结合 mount namespace 隐藏外部层级），内核只允许从 namespace 内修改 `/sys/kernel/cgroup/delegate` 列出的文件。
2. **委派隔离（Delegation Containment）**：
   - 被委派者**无法把外部进程拉进来，也无法把内部进程推出去**。
   - **用户权限检查**：非 root euid 写入 `cgroup.procs` 迁移进程时，必须**同时**对“目标组 `cgroup.procs`”以及“**源组与目标组的最近公共祖先**的 `cgroup.procs`”拥有写权限，否则返回 `-EACCES`。
   - **Namespace 检查**：源组和目标组必须对当前进程的 cgroupns 均可达，否则返回 `-ENOENT`。

---

### 2.5 核心接口文件速查表

所有核心控制文件均以 `cgroup.` 开头：

| 文件名 | 读写 | 作用与关键说明 |
| --- | --- | --- |
| `cgroup.procs` | RW | 进程 PID 列表；写 PID 迁移整进程（含全部线程） |
| `cgroup.threads` | RW | 线程 TID 列表；仅限同一 Threaded Domain 内迁移 |
| `cgroup.type` | RW | 仅非 root：`domain` / `domain threaded` / `domain invalid` / `threaded` |
| `cgroup.controllers` | RO | 当前节点可用的控制器列表 |
| `cgroup.subtree_control` | RW | 为直接子节点启用/禁用控制器（`+ctrl` / `-ctrl`） |
| `cgroup.events` | RO | 仅非 root，支持 `poll`/`inotify`：<br>• `populated`：本组及子孙是否有活进程（0/1）<br>• `frozen`：是否已完全冻结（0/1） |
| `cgroup.freeze` | RW | 仅非 root，写 `1` 递归冻结本组及全部子孙进程（仍可被致命信号杀死，也可移入/移出）；写 `0` 解冻；`cgroup.stat.local` 记录 `frozen_usec` |
| `cgroup.kill` | WO | 仅非 root，写 `1` 用 `SIGKILL` 原子杀死整棵子树（处理并发 `fork` 与迁移竞态；`threaded` 节点不可用，报 `EOPNOTSUPP`） |
| `cgroup.stat` | RO | 统计 `nr_descendants`（可见子孙数）、`nr_dying_descendants`（已删除但因内存等引用尚未彻底释放的“垂死”子孙数；进程无法再进入 dying 组）等 |
| `cgroup.max.descendants` / `cgroup.max.depth` | RW | 限制子孙节点最大数量和最大深度（默认 `max`） |
| `cgroup.pressure` | RW | 开关该节点自身的 PSI（Pressure Stall Information）统计（`1` 开/`0` 关，**非层级传播**，用于减少深层树的统计开销） |
| `irq.pressure` | RW | 中断/软中断（IRQ/SOFTIRQ）压力停顿信息 |

> **两大使用规范（Guidelines）**：
> 1. **Organize Once and Control**：迁移进程代价高，且**有状态资源（如已分配的内存页）不会随进程迁移而转移**。应在启动时就把工作负载放到对应 cgroup，运行期通过修改控制器参数动态调优，不要靠频繁迁进程来切换限额。
> 2. **避免命名冲突**：子目录和接口文件在同一个目录下！控制器名由小写字母和 `_` 组成且永不以 `_` 开头，也不以 `job`/`service`/`slice`/`unit`/`workload` 开头或结尾。用户自建 cgroup 推荐用 `_` 开头或使用上述语义后缀避免撞名。

---

## 三、四大资源分配模型与接口规范

cgroup v2 统一抽象了 4 种资源分配语义，理解这 4 个词就能读懂所有控制器的文件命名：

| 模型 | 含义与特性 | 是否可超卖 | 接口命名与默认值 | 典型例子 |
| --- | --- | --- | --- | --- |
| **Weights（权重）** | 按活跃子节点的权重比例分发剩余资源（**work-conserving，不浪费空闲资源**） | 不适用（按比值算） | `*.weight`：范围 `[1, 10000]`，默认 `100` | `cpu.weight`, `io.weight` |
| **Limits（上限）** | 硬性或节流式上限，超过即限流/拒绝/OOM | **可以**（子节点上限之和可超父节点） | `*.max` / `*.high`：范围 `[0, max]`，默认 `max` | `cpu.max`, `memory.max`, `io.max`, `pids.max` |
| **Protections（保护）** | 当所有祖先均未超保护水位时，保护本组该额度的资源不被回收/抢占 | **可以**（若子保护之和超父保护，按比例缩减或上限截断） | `*.min`（硬保底）/ `*.low`（软保护）：范围 `[0, max]`，默认 `0` | `memory.min`, `memory.low` |
| **Allocations（独占分配）** | 排他性独占有限资源 | **不可以**（超配会直接写入失败，迁移进程也可能被拒） | 范围 `[0, max]`，默认 `0` | 实时 CPU 带宽分配模型 |

**通用接口文件格式与约定**：
- **4 种文件格式**：换行分隔（如 `cgroup.procs`）、空格分隔（如 `cgroup.controllers`）、Flat keyed（`KEY VAL`）、Nested keyed（`KEY SUB_KEY0=VAL0 SUB_KEY1=VAL1`）。
- **单位约定**：时间默认**微秒（`usec`）**；百分比保留至少两位小数（如 `13.40`）；无穷大统一写作 `max`。
- **Default 覆盖写法**：带设备等键值的配置文件首行为 `default $VAL`，写 `default` 到某个具体键即可清除覆盖项。

---

## 四、核心控制器精讲

### 4.1 CPU 控制器（`cpu`）

负责按时间片比例或带宽上限分配 CPU 周期（不直接管主频，主频提示由 `uclamp` 负责）。

- **调度对象分类**：
  1. Fair-class 调度器进程（CFS / EEVDF）
  2. 带 `cgroup_set_*` 回调的 BPF 调度器（`sched_ext`）进程
  3. 其他（实时调度 `SCHED_FIFO`/`RR`/`DEADLINE` 及无回调的 BPF 调度器）
- **⚠️ 实时进程警告**：cgroup v2 目前尚未支持实时进程带宽控制。如果内核开启了 `CONFIG_RT_GROUP_SCHED`，**只要非 root cgroup 中存在任何 RT 进程，就无法启用 `cpu` 控制器**（需先把启动时进入非 root 的 RT 进程迁回 root）。

#### CPU 关键接口文件

| 文件 | 默认值 | 说明 |
| --- | --- | --- |
| `cpu.weight` | `100` | 权重 `[1, 10000]`，按比例竞争 CPU；若 `cpu.idle=1` 则显示 `0` |
| `cpu.weight.nice` | `0` | `cpu.weight` 的 `nice(2)` 映射视图，范围 `[-20, 19]` |
| `cpu.max` | `max 100000` | 格式 `$MAX $PERIOD`（微秒）。例如 `50000 100000` 表示每 100ms 最多用 50ms（0.5 核）；只写一个数字则只改 `$MAX` |
| `cpu.max.burst` | `0` | 允许突发借用的额外带宽，范围 `[0, $MAX]` |
| `cpu.stat` | 只读 | **无需开启控制器也存在**：<br>• `usage_usec`, `user_usec`, `system_usec`（统计本组及所有子孙全部进程）<br>**开启控制器后额外输出（仅 fair-class）**：<br>• `nr_periods`, `nr_throttled`, `throttled_usec`, `nr_bursts`, `burst_usec`（**非层级**：只算**本组自己的 `cpu.max`** 导致的节流） |
| `cpu.stat.local` | 只读 | 报告 `throttled_usec`：**本组实际运行队列被节流的总时间（含继承自祖先 `cpu.max` 的节流）** |
| `cpu.uclamp.min` / `.max` | `0` / `max` | 百分比形式（如 `12.34`）约束任务的最低/最高 CPU 利用率提示（对 `schedutil` 调频有效，含实时进程） |
| `cpu.idle` | `0` | 设为 `1` 时将整个 cgroup 设为类似 `SCHED_IDLE` 的极低优先级 |
| `cpu.pressure` | RW | CPU 的 PSI 指标 |

---

### 4.2 Memory 控制器（`memory`）

内存是**有状态资源**，涉及回收（Reclaim）、页缓存（Page Cache）、Swap 与 OOM，是 cgroup v2 中最精密复杂的控制器。

- **追踪的内存类型**：
  1. 用户态内存：Page Cache（文件缓存） + Anonymous Memory（匿名页，如堆/栈/`mmap(MAP_ANONYMOUS)`）
  2. 内核数据结构：如 dentries、inodes、pagetables、kernel_stack、slab 等
  3. TCP socket 缓冲区（`sock`）
- **写入对齐**：单位为**字节**，若写入非 `PAGE_SIZE` 倍数，读回时可能向上对齐到最近页大小。

#### 1）四条内存水位线（核心控制逻辑）

```text
  0 ────────── memory.min ──────── memory.low ──────── memory.high ──────── memory.max
                 (硬保底)            (软保护)           (限速/回收线)         (硬上限/OOM)
```

| 文件 | 默认值 | 行为语义（踩线后发生什么？） |
| --- | --- | --- |
| `memory.min` | `0` | **硬保护**：在有效 min 边界内的内存**任何情况下都不回收**；全系统实在没未受保护的可回收内存时宁可触发 OOM。受祖先 `memory.min` 限制（超配时按低于 min 的实际用量比例瓜分父级保护） |
| `memory.low` | `0` | **尽力保护（Best-effort）**：在有效 low 边界内**优先不回收**，除非其他未受保护组完全没有可回收内存。超过有效 low（或 min）后，回收压力**与超出量成正比** |
| `memory.high` | `max` | **推荐主力限流阀**：超限后对进程进行**节流（throttle）并强行进入同步直接回收（direct reclaim）**，**绝不触发 OOM killer**（极端情况下可能短时突破）。支持 `O_NONBLOCK` 打开后写入，跳过管理进程自己的同步回收开销 |
| `memory.max` | `max` | **硬上限兜底**：超限且无法回收到限额以下时，在该 cgroup 内触发 **OOM killer**（某些不可重试/高阶分配可能直接返回 `-ENOMEM` 而不触发 OOM）。同样支持 `O_NONBLOCK` |

> **为什么官方推荐主用 `memory.high` + `memory.max` 兜底？**
> 精确估计工作集非常困难。若只用硬上限（v1 `limit_in_bytes`），设紧了就 OOM，设松了浪费内存。v2 的 `memory.high` 可以设得更紧凑：超限只是渐进变慢并释放多余页，给外部监控代理留出观测和扩容/驱逐的时间窗口，再用 `memory.max` 防止失控程序撑爆宿主机。

#### 2）OOM、统计与事件文件

- **`memory.current`**：当前本组及子孙的总内存用量（只读）。
- **`memory.peak`**：创建以来（或上次往该文件写入非空字符串重置该 FD 以来）的峰值用量。
- **`memory.oom.group`**：默认 `0`。设为 `1` 时表示该组是**不可分割的整体工作负载**——一旦在该组触发 OOM，**整组及所有子孙进程一起被杀**（`oom_score_adj = -1000` 的进程豁免；且绝不会杀出该 cgroup 之外）。
- **`memory.reclaim`**：只写接口，主动触发回收，如 `echo "1G" > memory.reclaim`（也可传 `swappiness=N` 或 `max` 仅回收匿名页）；回收不足指定字节返回 `-EAGAIN`。注意主动回收不触发 socket memory balancing。
- **`memory.events`（聚合子树） & `memory.events.local`（仅本地）**：支持文件变更通知，关键字段：
  - `low`：虽低于 low 边界仍被回收的次数（通常意味着 low 被超配）。
  - `high`：因超出 `memory.high` 被节流/直接回收的次数。
  - `max`：即将突破 `memory.max` 的次数（若直接回收失败则进 OOM）。
  - `oom`：达到限制且分配即将失败的次数。
  - `oom_kill`：本组被 OOM killer 杀死的进程数。
  - `oom_group_kill`：发生整组 OOM 杀死的次数。
  - `sock_throttled`：关联网络 socket 被节流的次数。
- **`memory.stat` 关键字段分组（只读，按 key 查找，切勿依赖固定行号）**：
  - **内存构成**：`anon`（匿名页）、`file`（页缓存含 tmpfs/shmem）、`kernel`（总内核内存含 `kernel_stack`、`pagetables`、`sec_pagetables`、`percpu`、`sock`、`vmalloc`、`slab` [`slab_reclaimable` / `slab_unreclaimable`]）、`shmem`、`file_dirty`、`file_writeback`、`*_thp`、`hugetlb`（仅开启 `memory_hugetlb_accounting` 时）。
  - **LRU 状态**：`inactive_anon` / `active_anon` / `inactive_file` / `active_file` / `unevictable`。
  - **回收与缺页**：`pgfault`、`pgmajfault`、`pgscan(_kswapd|_direct|...)`、`pgsteal(_kswapd|_direct|...)`、`pswpin` / `pswpout`、`workingset_refault_*`、`zswpin` / `zswpout`。
- **`memory.numa_stat`**：按 NUMA 节点（`N0=... N1=...`）拆解各类内存分布（带 `npn` 标签的项不在此显示）。

#### 3）Swap 与 Zswap 独立控制

v2 抛弃了 v1 混乱的 `memory+swap` 联合计数，将 Swap 作为独立物理资源单独计量：
- **`memory.swap.current` / `memory.swap.peak`**：当前与峰值 swap 用量。
- **`memory.swap.max`**：Swap 硬上限；达上限后**禁止匿名页换出**，但只要还能回收其他内存（如干净页缓存），进程仍可继续运行。
- **`memory.swap.high`**：Swap 节流线（“不归点”设计）；超出后该组所有进一步的内存分配都会被节流，便于用户态自定义 OOM 处理代理介入。健康负载不应触及此线。
- **`memory.swap.events`**：记录 `high`、`max`、`fail`（因系统 swap 耗尽或达 `max` 导致的失败次数）。
- **`memory.zswap.current` / `memory.zswap.max` / `memory.zswap.writeback`**：控制 zswap 压缩后端内存上限，以及是否允许向磁盘 swap 设备写回（`writeback=0` 仅禁写磁盘，仍允许写入 zswap 池）。

#### 4）内存归属原则（Memory Ownership）
- **First-touch 记账**：谁首次实例化/触碰该内存页，就记在哪个 cgroup 账上，直到释放为止；**把进程迁走不会转移它此前已占用的内存账单**。
- **跨组共享文件页**：多个 cgroup 读写同一文件时页归属是不确定的，但随时间推移会倾向于留在内存充裕、回收压力小的组。若某组扫过大量后续由其他组频繁使用的文件，可调用 `POSIX_FADV_DONTNEED` 主动放弃页面归属。

---

### 4.3 IO 控制器（`io`）

控制块设备 IO 分配，支持两种路线：
1. **绝对带宽/IOPS 限流（`blk-throttle`）**：对所有块设备通用。
2. **权重/延迟/优先级**：基于代价模型 `iocost`（`CONFIG_BLK_CGROUP_IOCOST`）或 BFQ 调度器，以及 `iolatency` / `ioprio`。

- **`io.stat`（只读）**：按 `$MAJ:$MIN` 设备号统计 `rbytes`、`wbytes`、`rios`、`wios`、`dbytes`（discard）、`dios`。
- **`io.max`（读写）**：按设备号设置 `rbps`、`wbps`、`riops`、`wiops`（用 `max` 取消单项限制），例如：
  ```bash
  echo "8:16 rbps=2097152 wiops=120" > io.max
  ```
- **`io.weight`（读写）**：默认 `default 100`，支持按 `$MAJ:$MIN $WEIGHT` 覆盖（范围 `[1, 10000]`）；需配合根节点的 `io.cost.qos` 与 `io.cost.model`（linear 模型含 `rbps`/`wbps`/`rseqiops`/`wseqiops`/`rrandiops`/`wrandiops`/`flushiops`）。
- **Writeback（脏页回写）**：横跨 `memory` 与 `io` 域。**目前仅 `ext2`、`ext4`、`btrfs`、`f2fs`、`xfs` 支持 cgroup writeback**（其他文件系统回写 IO 统统算在 root 上）。写回按 inode 归属 cgroup；若某组长期在另一个组拥有的 inode 上制造大量脏页（foreign pages），内核会切换该 inode 的归属，但**不建议多 cgroup 同时写同一个文件**。
- **IO Latency（`io.latency`）**：格式 `MAJ:MINOR target=<usec>`。Work-conserving：只要大家都达标就不干预；一旦高优先级组延迟超标，就对同级（peer）中目标延迟更宽松的组实施**队列深度节流（Queue depth throttling，最低压到 1）**，并对 swap/元数据等不能直接卡住的 IO 采用**人工延迟注入（Artificial delay induction）**。
- **IO Priority（`io.prio.class`）**：控制请求的 I/O 优先级类别：`no-change`、`promote-to-rt`、`restrict-to-be`、`idle`。
- **`io.pressure`**：IO 的 PSI 指标。

---

### 4.4 PID 控制器（`pids`）

防止 fork 炸弹在触及内存限制前耗尽系统任务槽（**注意：内核按 TID 线程计数**）：
- `pids.max`：允许的最大任务数（默认 `max`）。
- `pids.current` / `pids.peak`：当前及历史峰值任务数。
- `pids.events` / `pids.events.local`：记录 `max`（因触及 `pids.max` 导致 fork/clone 被拒的次数）。
- **特殊规则**：修改 `pids.max` 使其小于 `pids.current`、或迁入进程导致超限是**允许的**（组织操作不被阻断）；但之后任何会导致超限的 `fork()` / `clone()` 都会失败并返回 `-EAGAIN`。

---

### 4.5 Cpuset 控制器（`cpuset`）

在 NUMA 大机器上约束进程能使用的物理 CPU 核心和内存节点，避免跨节点访存惩罚。同样严格遵循层级子集约束。

- **基础分配文件**：
  - `cpuset.cpus`（请求列表，如 `0-4,6,8-10`；空值表示继承最近非空祖先） vs `cpuset.cpus.effective`（**实际生效**的核心列表；若请求与父级完全无交集，非分区组退化为使用父级可用核；受 CPU hotplug 影响）。
  - `cpuset.mems` vs `cpuset.mems.effective`（内存节点约束。**修改 `cpuset.mems` 会触发内存页迁移**，开销大且可能不完全，建议先配好再放任务，且多线程进程以主线程为内存宿主）。
- **Cpuset Partition（独占分区）**：
  - `cpuset.cpus.partition`：`member`（默认普通成员）、`root`（分区根，拥有 `cpuset.cpus.exclusive.effective` 的独占核，其他分区不能使用）、`isolated`（独占且关闭调度器负载均衡，排除出 unbound workqueue）。状态非法时会显示 `root invalid (<reason>)`。
  - 支持 **Local partition**（父节点也是有效分区根）和 **Remote partition**（沿祖先向下显式配置 `cpuset.cpus.exclusive` 独占核，跨非分区父节点建立，但不可建在 local partition 之下）。
  - `cpuset.cpus.isolated`（仅 root）：列出所有孤立分区或启动参数 `isolcpus` 隔离的核心。

---

### 4.6 Device 及其他控制器速查

| 控制器 | 核心机制与关键文件 | 特殊说明 |
| --- | --- | --- |
| **Device** | **没有接口文件！** 基于 cgroup BPF（`BPF_PROG_TYPE_CGROUP_DEVICE` + `BPF_CGROUP_DEVICE`） | 内核向 BPF 程序传入 `bpf_cgroup_dev_ctx`（含 mknod/read/write 及主次设备号），返回 `0` 则拒绝（`-EPERM`），非 `0` 放行 |
| **RDMA (`rdma`)** | `rdma.max`、`rdma.current`、`rdma.peak`、`rdma.events(.local)` | 限制 IB/RDMA 设备的 `hca_handle` 与 `hca_object`；重名设备需带 `index=N`，否则报 `-ENOTUNIQ` |
| **DMEM (`dmem`)** | `dmem.capacity`（仅 root）、`dmem.max`/`min`/`low`、`dmem.current`、`dmem.peak` | 按字节管理设备显存等内存区域（如 `drm/0000:03:00.0/vram0`），语义同 memory 控制器 |
| **HugeTLB (`hugetlb`)** | `hugetlb.<size>.current` / `.max` / `.events(.local)` / `.numa_stat` | 在 page fault 时强制检查大页上限 |
| **Misc (`misc`)** | `misc.capacity`（root）、`misc.current`、`misc.peak`、`misc.max`、`misc.events(.local)` | 管理平台标量杂项资源；**先到先计费，迁移进程不转移已扣减额** |
| **perf_event** | 无额外控制文件 | 若未挂载在 v1，自动在 v2 启用，支持按 cgroup v2 路径过滤 `perf` 事件 |

> **Non-normative（非稳定 API 提示）—— Root 组进程行为**：
> - `cpu`：root 组内每个线程被视作直接挂在 root 下的独立子组，权重由线程 `nice` 映射（nice 0 对应 `100`）。
> - `io`：root 组进程统一放在一个权重为 `200` 的隐式叶子节点中参与竞争。

---

## 五、Cgroup Namespace：与容器视图的配合

没有 cgroup namespace 时，容器内执行 `cat /proc/self/cgroup` 会直接暴露宿主机路径（如 `0::/batchjobs/container_id1`），造成信息泄露，也不利于容器内自建子目录。

1. **创建与生命周期**：通过 `clone(2)` 或 `unshare(2)` 传入 `CLONE_NEWCGROUP` 创建（多线程进程调用时作用于整个进程）。只要还有进程在里面或被 mount 钉住，ns 就存活。
2. **`cgroupns root` 的固定性**：创建 namespace 时调用进程当时所在的 cgroup，即为该 ns 的 `cgroupns root`。**即使创建者随后被迁移到其他 cgroup，`cgroupns root` 也不会改变！**
3. **相对路径视角**：
   - 在自己 ns 内查看：看到 `0::/`（如果迁进子目录 `sub_cgrp_1`，则看到 `0::/sub_cgrp_1`）。
   - 在 init ns 查看：看到真实全路径 `0::/batchjobs/container_id1/sub_cgrp_1`。
   - 在兄弟 ns（如根在 `container_id2`）查看：看到相对路径 `0::/../container_id2/sub_cgrp_1`（以 `/` 开头表示相对查看者自身 ns 的根）。
4. **`setns(2)` 条件**：进程必须同时对**当前 userns** 和 **目标 cgroupns 所属的 userns** 拥有 `CAP_SYS_ADMIN`。注意：`setns` **不会**自动把进程迁入目标 cgroupns root，需要外部显式迁移。
5. **在容器内挂载 `cgroup2`**：在非 init cgroupns（配合 mountns 和对应 `CAP_SYS_ADMIN`）中执行 `mount -t cgroup2 none $MOUNT_POINT`，挂载出来的根目录**直接就是该容器的 `cgroupns root`**，从而实现真正的容器内安全嵌套视图。

---

## 六、设计复盘：为什么 v2 要全面取代 v1？（高频对比/面试要点）

### 被明确废弃的 v1 核心特性
- 多层级（包括 `name=` 命名层级）不再支持；
- 所有 v1 挂载选项废弃；
- `tasks` 文件移除（用 `cgroup.threads` / `cgroup.procs`），`cgroup.procs` 不再保证排序；
- `cgroup.clone_children` 移除；
- `/proc/cgroups` 对 v2 无意义（改用根目录的 `cgroup.controllers` 和 `cgroup.stat`）。

### v1 五大顽疾与 v2 解法对照

| 痛点维度 | cgroup v1 的问题 | cgroup v2 的解法 |
| --- | --- | --- |
| **1. 多层级混乱** | 不同控制器可挂载到完全正交的树上。导致工具类控制器（如 freezer）无法跨树通用；用户态重复管理多棵相似的树；`/proc/$PID/cgroup` 长度无限；**控制器间无法协同**（如 memory 与 io 的 writeback 联动） | **单棵统一树**，不同控制器可在树上选择性逐层向下开启（按需控制粒度），天然支持 writeback 等跨控制器协同 |
| **2. 线程粒度滥用** | 允许同进程线程散落不同 cgroup，模糊了“系统管理接口”与“应用 syscall API”的界限；应用去读 `/proc/self/cgroup` 再写 sysfs 极易产生竞态 | 默认**进程粒度**；仅对确实需要线程细分的 4 个控制器开放可控的 `threaded` 子树模式 |
| **3. 内部节点竞争** | 同一组里既有进程又有子组时，各控制器处理方式完全割裂（CPU 把线程当子组算，IO 造隐藏 `leaf_` 节点，Memory 干脆未定义） | 核心层强推 **No Internal Process Constraint**，非 root 域节点放进程就不能给下级开控制器 |
| **4. 接口与通知不一致** | 空组通知靠全局 fork 一个用户态 helper 二进制（无法递归/委派）；新组默认限制、旋钮命名和统计单位杂乱无章 | `cgroup.events` 原生 `poll`/`inotify` 递归通知；统一 `weight` / `min` / `low` / `max` / `high` / `events` 规范与微秒/字节单位 |
| **5. Memory 控制器缺陷** | `soft_limit` 全局红黑树无层级语义且回收过激；`limit_in_bytes` 只有硬上限易 OOM 且调小限额存在竞态；`memsw` 绑定内存和 swap 违背物理资源独立计费 | 引入可委派的 `memory.low`；引入先限速不杀进程的 `memory.high` + 硬兜底 `memory.max`（先设限再回收/OOM 无竞态）；拆分独立 `memory.swap.*` |

---

## 七、实用速查与实验验证命令

### 7.1 环境自检（5 条命令摸清系统状态）

```bash
# 1. 确认挂载的是 unified cgroup2（而非混合 v1）
mount | grep cgroup
stat -fc %T /sys/fs/cgroup        # 输出 cgroup2fs 即纯 v2

# 2. 查看当前可用的控制器与根下已开启的控制器
cat /sys/fs/cgroup/cgroup.controllers
cat /sys/fs/cgroup/cgroup.subtree_control

# 3. 查看当前 shell 所在的 cgroup
cat /proc/self/cgroup             # 形如 0::/user.slice/...
```

### 7.2 配合 systemd 验证 CPU 与 Memory 控制（L4 实验速查）

在现代 Linux 发行版中，systemd 接管了 `/sys/fs/cgroup`，手动测试单次任务的限制推荐使用 `systemd-run --scope`（自动建子组、遵守 No Internal Process 约束并负责清理）：

```bash
# 1. CPU 带宽限制验证（限制最多 0.2 核：20ms / 100ms）
systemd-run --user --scope -p CPUQuota=20% -- bash -c '
  echo "cgroup: $(cat /proc/self/cgroup)"
  # 找到对应路径后观察 cpu.max 与 cpu.stat 中的 nr_throttled / throttled_usec
  yes > /dev/null &
  PID=$!
  sleep 2
  kill $PID 2>/dev/null
'

# 2. 查看对应 scope 的 cpu.max 与 cpu.stat（以实际路径为准）
cat /sys/fs/cgroup/.../cpu.max      # 预期：20000 100000
cat /sys/fs/cgroup/.../cpu.stat     # 关注 nr_throttled 与 throttled_usec

# 3. Memory 硬上限与 OOM 事件验证（例如限制 32M，关闭 swap 保证快速触发）
systemd-run --user --scope -p MemoryMax=32M -p MemorySwapMax=0 -- python3 -c '
a = bytearray(64 * 1024 * 1024)
'
# 运行被杀后（通常退出码 137 = 128 + SIGKILL），若组未立即销毁可查看 memory.events 的 max/oom/oom_kill 计数，或通过 journalctl -k 核对内核 OOM 记录
```

### 7.3 常见报错速查表

| 报错 | 最常见原因 |
| --- | --- |
| 写 `cgroup.subtree_control` 报 `EBUSY` | 当前非 root 组里**还有活进程**（违反 No Internal Process Constraint），或**父组没开**对应控制器（或内核开了 `CONFIG_RT_GROUP_SCHED` 且非 root 存在 RT 进程） |
| 写 `cgroup.subtree_control` 报 `ENOENT` | 父组还没向本组下发该控制器（检查上级 `cgroup.subtree_control`） |
| 写 `cgroup.procs` 报 `EACCES` / `ENOENT` | 委派边界阻断（没有源/目标公共祖先 `cgroup.procs` 写权限，或跨 cgroupns 不可达） |
| 读/写线程节点报错 `EOPNOTSUPP` | 节点处于 `domain invalid` 状态；或在 `threaded` 节点读 `cgroup.procs` / 写 `cgroup.kill`；或向 `threaded` 子树开 domain 控制器 |
