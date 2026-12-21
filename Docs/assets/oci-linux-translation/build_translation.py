from pathlib import Path
import re, html, json
from markdown_it import MarkdownIt

BASE = Path(__file__).resolve().parent
SOURCE = (BASE / 'config-linux.md').read_text(encoding='utf-8')
SHA = (BASE / 'revision.txt').read_text().strip()
MD = MarkdownIt('commonmark', {'html': True}).enable('table')
SECTIONS = []

def add(anchor, title, text):
    SECTIONS.append((anchor, title, text.strip()))

add('linuxContainerConfiguration', 'Linux 容器配置', '''
本文定义容器配置中 **Linux 专用部分**的结构。Linux 容器规范利用命名空间（namespaces）、控制组（cgroups）、能力（capabilities）、Linux 安全模块（LSM）、文件系统隔离环境等内核功能，实现规范要求。

> **译注：** 本文主要对应 `config.json` 的 `linux` 对象，但下文资源控制字段位于 `linux.resources` 内。`process`、`root`、`mounts` 等通用字段在另一份 `config.md` 中定义。不要把文中所有字段都直接放到 `linux` 下一层。
''')
add('configLinuxDefaultFilesystems', '默认文件系统', '''
Linux 的应用程序二进制接口（ABI）不仅包括系统调用，也包括若干特殊文件路径。预期在 Linux 环境运行的应用，很可能要求这些路径已正确配置。

每个容器的文件系统中**应当**提供以下文件系统：

| 路径 | 文件系统类型 |
| --- | --- |
| `/proc` | `proc` |
| `/sys` | `sysfs` |
| `/dev/pts` | `devpts` |
| `/dev/shm` | `tmpfs` |

> **译注：** 这些不是普通的数据目录。`/proc` 提供进程和内核信息，`/sys` 提供设备及内核对象视图，`/dev/pts` 用于伪终端，`/dev/shm` 通常用于共享内存。仅创建同名空目录不等于提供了相应文件系统。
''')
add('configLinuxNamespaces', '命名空间（Namespaces）', '''
命名空间把全局系统资源封装起来，使其中的进程看起来拥有该资源的独立实例。对这些资源的修改，对同一命名空间中的其他进程可见，对外部进程不可见。更多背景见 `namespaces(7)`。

使用 `linux.namespaces` 数组配置命名空间，每项的字段如下。

**`type`：字符串，必填。** 命名空间类型。运行时**应当**支持：

| 值 | 原文定义的用途 |
| --- | --- |
| `pid` | 容器内进程只能看到同一容器或同一 PID 命名空间内的其他进程 |
| `network` | 容器拥有自己的网络栈 |
| `mount` | 容器拥有独立的挂载表 |
| `ipc` | 容器内进程通过系统级 IPC 与同一容器内的其他进程通信 |
| `uts` | 容器可以拥有自己的主机名和域名 |
| `user` | 将宿主机用户 ID、组 ID 映射为容器内的用户和组 ID |
| `cgroup` | 容器获得 cgroup 层级结构的独立视图 |
| `time` | 容器可以拥有自己的时钟视图 |

**`path`：字符串，可选。** 指向命名空间文件。它**必须**是运行时挂载命名空间内的绝对路径。运行时**必须**把容器进程放入该路径关联的命名空间；如果该命名空间类型与 `type` 不符，**必须报错**。

若该项没有指定 `path`，运行时**必须**新建对应类型的容器命名空间。

若数组中完全没有列出某种命名空间，容器**必须继承**运行时的对应命名空间。若同一个 `type` 出现多次，运行时**必须报错**。

> **译注：** “列出类型但不写 path”与“根本不列出该类型”正好不同：前者新建，后者继承。`cgroup` namespace 只隔离视图，资源额度要另配 `resources`。这里的 IPC 主要指受该 namespace 管理的 System V IPC、POSIX 消息队列等，不表示所有跨进程通信都被禁止。PID namespace 有父子层级；时间 namespace 也不是给每个容器重新造一套硬件时钟。
''')
add('configLinuxUserNamespaceMappings', '用户命名空间映射', '''
**`uidMappings`：对象数组，可选。** 描述用户命名空间中宿主机 UID 与容器 UID 的映射。

**`gidMappings`：对象数组，可选。** 描述宿主机 GID 与容器 GID 的映射。

每一项包含：

| 字段 | 类型／要求 | 含义 |
| --- | --- | --- |
| `containerID` | `uint32`，必填 | 容器中这段映射的起始 UID 或 GID |
| `hostID` | `uint32`，必填 | 宿主机中与 `containerID` 对应的起始 UID 或 GID |
| `size` | `uint32`，必填 | 连续映射的 ID 数量 |

运行时**不应当**通过修改相关文件系统的所有权来实现这种映射。映射条目的数量**可能**受内核限制，详见 `user_namespaces(7)`。

> **译注：** 下面原例表示：容器 ID 0 对应宿主机 ID 1000，容器 ID 1 对应 1001，依此类推，共 32000 个。它不是把一个宿主机用户复制成 32000 个用户，也不是把所有文件递归 `chown`。容器中的 UID 0 不因此等于宿主机上的 UID 0。
''')
add('configLinuxTimeOffset', '时间命名空间偏移', '''
**`timeOffsets`：对象，可选。** 设置时间命名空间的偏移，详见 `time_namespaces(7)`。

对象的键是时钟名称，值是含以下字段的对象：

| 字段 | 类型／要求 | 含义 |
| --- | --- | --- |
| `secs` | `int64`，可选 | 容器内该时钟的偏移秒数 |
| `nanosecs` | `uint32`，可选 | 偏移的纳秒部分 |

> **译注：** 这是调整受时间命名空间支持的时钟视图，不是任意修改宿主机时间或时区。
''')
add('configLinuxDevices', '设备', '''
**`linux.devices`：对象数组，可选。** 列出容器中**必须**提供的设备。运行时**可以**采用任意合适方式提供，例如 `mknod`、从运行时挂载命名空间进行绑定挂载，或使用符号链接。

每项结构：

| 字段 | 类型／要求 | 含义与约束 |
| --- | --- | --- |
| `type` | 字符串，必填 | 设备类型：`c`、`b`、`u` 或 `p`，详见 `mknod(1)` |
| `path` | 字符串，必填 | 容器内完整路径；若该路径已有与要求不符的文件，运行时必须报错。可以位于容器文件系统任意位置，不限于 `/dev` |
| `major`、`minor` | `int64`，除 `type=p` 外必填 | 主设备号、次设备号 |
| `fileMode` | `uint32`，可选 | 文件权限模式，使用十进制数，不是八进制数 |
| `uid` | `uint32`，可选 | 容器命名空间中设备所有者的用户 ID |
| `gid` | `uint32`，可选 | 容器命名空间中设备所有组的组 ID |

多个设备**不应当**使用相同的 `type`、`major`、`minor` 组合。设备访问还可以通过 cgroups 控制。

容器**不得**访问既未在 `devices` 数组显式列出、又不属于默认设备列表的设备节点。原因是基于虚拟机的运行时需要调整设备节点；访问未调整的节点可能产生未定义行为。

> **译注：** `c`/`u` 表示字符设备，`b` 表示块设备，`p` 表示 FIFO。例中的 `438` 是八进制权限 `0666` 的十进制写法，`432` 对应 `0660`。本节决定“提供哪些设备节点”；后面的 `linux.resources.devices` 决定“允许哪些设备操作”，不要混为一谈。
''')
add('configLinuxDefaultDevices', '默认设备', '''
除显式配置的设备外，运行时还**必须**提供：

- `/dev/null`
- `/dev/zero`
- `/dev/full`
- `/dev/random`
- `/dev/urandom`
- `/dev/tty`
- 若配置启用了 `terminal`，通过把伪终端 pty 绑定挂载到 `/dev/console` 来设置该路径。
- `/dev/ptmx`：绑定挂载或符号链接到容器的 `/dev/pts/ptmx`。

> **译注：** `/dev/null` 丢弃写入的数据；`/dev/zero` 读出零字节；`/dev/full` 常用于测试空间不足；`/dev/tty` 与控制终端有关。规范要求这些基础设备，是为了让常见 Linux 程序正常工作。
''')
add('configLinuxNetworkDevices', '网络设备', '''
Linux 网络设备负责收发数据包。它们不是 `/dev` 下的设备文件，而由内核中的 `net_device` 数据结构表示。一个网络设备只能属于一个网络命名空间，其操作方式也不同于普通文件操作。

- **物理网络设备**对应网卡等硬件接口，例如 `eth0`、`enp0s3`，直接关联物理网络硬件。
- **虚拟网络设备**是软件定义的接口，例如回环设备 `lo`、虚拟以太网对 `veth`、网桥 `br0`、VLAN、MACVLAN，由内核创建和管理，不对应物理硬件。

本节配置只处理：按名称识别已有网络设备，并将其从宿主机网络命名空间移入容器网络命名空间。它不负责设备创建，也不覆盖 IP 地址分配、路由、DNS 等网络配置工作。

**`netDevices`：对象，可选。** 指定容器中**必须**可用的一组网络设备。运行时负责移动它们，具体机制由实现决定。对象的键是原设备名，每个值是一个对象：

- **`name`：字符串，可选。** 设备在容器网络命名空间内使用的名称。省略时沿用宿主机名称。

运行时**必须**检查接口是否可以移入容器命名空间；目标命名空间若已存在指定名称的设备，**必须报错**。

运行时**必须**保留接口已有属性，包括任意地址族中具有全局作用域 `RT_SCOPE_UNIVERSE`、标记为永久地址 `IFA_F_PERMANENT` 的 IP 地址，定义参见 RFC 3549 第 3.3.2 节，以保留预期用于持久对外通信的地址。

移动完成后，运行时**必须**把设备状态设为 `up`，使容器可以通过该设备收发数据包。

> **译注：** 这里是移动已有接口，不是复制网卡。新建 network namespace 也不等于网络已经联网；IP、路由、DNS 等仍需其他组件配置。
''')
add('Namespace Lifecycle and Container Termination', '命名空间生命周期与容器终止', '''
运行时**不得**主动管理容器网络命名空间内部接口的生命周期和配置。网络接口天然属于该命名空间，因此其生命周期由命名空间所有者管理，通常是更高层的容器运行时编排组件，而非容器内直接运行的进程。

在命名空间删除之前，运行时**不得**尝试把接口移出。这一规定基于：

- **命名空间所有权：** 网络接口关联的命名空间不一定由当前运行时直接管理。
- **突然终止：** 即使运行时负责管理命名空间，容器进程崩溃或执行完成时，它也不能可靠地参与删除流程。

网络命名空间释放时，由内核清理：可迁移的物理网络设备移回初始网络命名空间，`veth`、`macvlan` 等虚拟设备被销毁。用户若需要自定义清理，可利用命名空间编排器现有功能或 post-stop 钩子。

**物理接口重命名与 systemd：** 若在容器内重命名物理接口，命名空间删除后内核会保留新名字把它移回初始网络命名空间。如果名称冲突，内核会改名为 `dev%d`。可通过 systemd 的 `udevd`、`networkd` 规则获得可预测的名称，详见原文的 Predictable Network Interface Names 链接。

> **译注：** 原文将命名空间释放简化为“最后一个进程退出”。严格来说，打开的 namespace 文件描述符、绑定挂载等引用也可能保持其存活。实际清理由命名空间真正释放触发。下面原例把宿主机 `eth0` 移入容器，并命名为 `container_eth0`。
''')
add('configLinuxControlGroups', '控制组（cgroups）', '''
控制组用于限制容器资源用量并控制设备访问。它通过不同控制器管理 CPU、内存、I/O、任务数量（pids）、网络、RDMA 等资源，详见内核 cgroups 文档。

运行时在 `create`、`start`、`exec` 等特定容器操作中，**可以**检查目标 cgroup 是否适合该操作；检查失败则**必须报错**。例如 cgroup 已被冻结，或者执行 `create` 时目标 cgroup 不是空的。接受这些配置可能导致用户无法预料的结果，例如操作一个容器却影响另一个容器。

> **译注：** 本节综合包含不同 cgroup 版本的控制器字段，不能认为所有字段在 v1、v2 上都原样有效。namespace 主要改变资源视图；cgroup 主要限制和统计一组任务的资源使用。
''')
add('configLinuxCgroupsPath', 'Cgroup 路径', '''
**`cgroupsPath`：字符串，可选。** 指定 cgroup 路径，用来控制容器在 cgroup 层级中的位置，或把新进程放入已有容器的 cgroup。

值**必须**是绝对路径或相对路径：

- 以 `/` 开头的绝对路径：运行时**必须**相对于 cgroup 挂载点解释，而不是相对于普通文件系统根目录。
- 不以 `/` 开头的相对路径：运行时**可以**相对于其自行决定的 cgroup 层级位置解释。

若指定了值，相同的 `cgroupsPath` **必须**始终对应同一 cgroup 位置；若省略，运行时**可以**选择默认路径。运行时**可以**认定某些值无效，若如此则**必须报错**。

实现可以自由命名 cgroup，规范不规定命名方案。基于 cgroup v2 文档中的理由，本规范不支持为每个控制器单独指定不同路径。目标 cgroup 不存在时会创建。

通过 `linux.resources` 配置容器 cgroups。只有需要更新限制时才指定 `resources`；例如在已有容器内启动新进程、不改变限制时，可省略它。

运行时**可以**将容器进程关联到超出 `resources` 所必需范围的其他 cgroup 控制器。
''')
add('Cgroup ownership', 'Cgroup 所有权', '''
运行时**可以**按下面规则修改（或促使其他组件修改）容器 cgroup 的所有者：目标所有者是容器配置 `process.user.uid` 映射到宿主机后的 UID，即执行容器进程的用户对应的宿主机身份。

使用 cgroups v1 时，运行时**不应当**修改容器 cgroup 的所有权，因为 v1 的 cgroup 委派不安全。

除非同时为容器创建新的 cgroup namespace，否则运行时**不应当**修改 cgroup 所有权。通常对应 `linux.namespaces` 中存在 `type: "cgroup"` 且未设置 `path`。

在上述条件下，当且仅当 cgroup 文件系统将以读写方式挂载时，运行时**应当**修改所有权。即 `mounts` 中存在同时满足以下条件的项：

- `source` 为 `"cgroup"`。
- `destination` 为 `"/sys/fs/cgroup"`。
- `options` 不包含 `"ro"`。

若不存在这种挂载，运行时**不应当**修改所有权。

修改时，运行时**应当只**修改容器 cgroup 目录以及其中被 `/sys/kernel/cgroup/delegate` 列出的文件。详见 `cgroups(7)`。所列文件并不一定全部存在；运行时**不得**因此失败，并**应当**修改实际存在的文件。

若 `/sys/kernel/cgroup/delegate` 不存在，运行时**必须**使用下面的备用列表：`cgroup.procs`、`cgroup.subtree_control`、`cgroup.threads`。

运行时**不应当**修改其他文件的所有权，否则可能让容器提高自己的资源限额或产生其他非预期行为。

> **译注：** “委派”是允许容器用户管理自己的 cgroup 子层级，不是允许它修改上级为自己设置的配额。下面的原文示例用于展示字段结构，其中软限制大于硬限制；请勿把原例当作通用部署参数。
''')
add('configLinuxDeviceAllowedlist', '允许访问的设备列表', '''
**`linux.resources.devices`：对象数组，可选。** 配置设备访问允许列表。运行时**必须按照列出的顺序**应用规则。

| 字段 | 类型／要求 | 含义 |
| --- | --- | --- |
| `allow` | 布尔值，必填 | 该项表示允许还是拒绝 |
| `type` | 字符串，可选 | `a` 为全部设备、`c` 为字符设备、`b` 为块设备；省略表示全部，即 `a` |
| `major`、`minor` | `int64`，可选 | 主、次设备号；省略表示全部，对应文件系统接口中的 `*` |
| `access` | 字符串，可选 | `r`（读）、`w`（写）、`m`（创建设备节点）的组合 |

> **译注：** 原例先拒绝所有设备的 `rwm` 操作，再允许字符设备 10:229 的读写、块设备 8:0 的只读。这是访问控制，不负责创建设备节点。前面的 `linux.devices` 和这里各管一件事。
''')
add('configLinuxMemory', '内存', '''
**`memory`：对象，可选，位于 `linux.resources`。** 对应 cgroup 的 memory 子系统，用于设置容器内存用量限制，详见内核 memory 控制器文档。内存限值以字节为单位；`-1` 表示不限制。

| 字段 | 类型／要求 | 含义 |
| --- | --- | --- |
| `limit` | `int64`，可选 | 内存用量上限 |
| `reservation` | `int64`，可选 | 内存软限制 |
| `swap` | `int64`，可选 | **内存加 Swap 的总用量**上限 |
| `kernel` | `int64`，可选，不推荐 | 内核内存硬限制 |
| `kernelTCP` | `int64`，可选，不推荐 | 内核 TCP 缓冲区内存硬限制 |

以下字段不直接表示容量限制，但同属 memory 控制器：

- **`swappiness`：`uint64`，可选。** 设置内存扫描的 swappiness 参数，参见 `vm.swappiness`；范围 0～100，值越高越倾向换出。
- **`disableOOMKiller`：布尔值，可选。** 控制是否禁用 OOM killer。默认启用；值为 `false` 时启用，`true` 时禁用。原文描述启用时，尝试超出内存限制的任务会由 OOM killer 终止。
- **`useHierarchy`：布尔值，可选。** 是否启用层级内存记账。为 `true` 时，子 cgroup 共享本 cgroup 的内存限制。
- **`checkBeforeUpdate`：布尔值，可选。** 设置新限制前检查当前内存用量。为 `true` 时，运行时**可以**检查新限制是否小于当前用量，若发现小于当前用量则**必须**拒绝。原文指出，v1 内核拒绝低于当前用量的新限制，而 v2 可能触发 OOM killer；本项可用于在 v2 上模拟该 v1 行为。

> **译注：** 软限制不是预先分配或保证拿到的内存；OCI 的 `swap` 也不要直接等同于 v2 文件 `memory.swap.max`，后者表示 swap 本身。实际内存超限可能先触发回收，再走 OOM 处理，不能把原文简化描述理解为“任何一次越界都立即杀掉该分配者”。字段是否受支持仍取决于内核、cgroup 版本及运行时。
''')
add('configLinuxCPU', 'CPU', '''
**`cpu`：对象，可选，位于 `linux.resources`。** 对应 cgroup 的 cpu 和 cpusets 子系统，详见内核 cpusets 文档。

| 字段 | 类型／要求 | 含义 |
| --- | --- | --- |
| `shares` | `uint64`，可选 | 该组任务可分配 CPU 时间的相对权重 |
| `quota` | `int64`，可选 | 每个 `period` 中该组所有任务合计允许运行的微秒数；若为有效正值，必须不小于 `burst`，运行时可以报错 |
| `burst` | `uint64`，可选 | 每个周期内可用于突发执行的累计额外 CPU 时间上限，单位微秒；不得大于正的 `quota`，运行时可以报错 |
| `period` | `uint64`，可选 | 重新分配 CPU 时间额度的周期，单位微秒，仅用于 CFS 调度器 |
| `realtimeRuntime` | `int64`，可选 | 每个实时周期中该组任务可使用的运行时间，单位微秒 |
| `realtimePeriod` | `uint64`，可选 | 类似 `period`，但用于实时调度器 |
| `cpus` | 字符串，可选 | 可运行的 CPU 列表，逗号分隔、连字符表示范围，例如 `0-3,7` 表示 0、1、2、3、7 |
| `mems` | 字符串，可选 | 可使用的内存节点列表，格式同上 |
| `idle` | `int64`，可选 | 以最低权重配置 cgroup：0 为默认行为，1 为 SCHED_IDLE |

> **译注：** `shares` 是竞争时的相对权重，不是固定百分比。忽略突发等因素时，`quota / period` 表示可用 CPU 时间约相当于几个核：例如 50000/100000 约为半个核。`cpus` 则限制能在哪些 CPU 上运行。`mems` 指 NUMA 内存节点，不是内存容量；`idle` 也不应与给每个线程设置相同调度策略混为一谈。
''')
add('configLinuxBlockIO', '块设备 I/O', '''
**`blockIO`：对象，可选，位于 `linux.resources`。** 对应 blkio 子系统，配置块 I/O 控制器。参见 cgroup v1 的 blkio 或 v2 的 io 文档。

原文指出，受内核实现约束，cgroup v1 的 I/O 节流只作用于 Direct I/O；v2 没有这一限制。

- **`weight`：`uint16`，可选。** 整个 cgroup 的默认权重，对所有设备生效，除非被单设备规则覆盖。
- **`leafWeight`：`uint16`，可选。** 类似 `weight`，用于决定本 cgroup 的任务与其子 cgroup 竞争时的权重。
- **`weightDevice`：对象数组，可选。** 为单个设备配置带宽权重；每项包含必填的 `major`、`minor`（`int64`），以及可选的 `weight`、`leafWeight`（`uint16`）。其中 `leafWeight` 仅用于 CFQ 调度器，表示与子 cgroup 竞争时的设备带宽权重。每项**必须至少**提供 `weight` 或 `leafWeight` 之一，也**可以**同时提供。
- **`throttleReadBpsDevice`、`throttleWriteBpsDevice`：对象数组，可选。** 配置设备读／写带宽上限。每项必须包含 `major`、`minor`（`int64`），以及 `rate`（`uint64`），单位为字节/秒。
- **`throttleReadIOPSDevice`、`throttleWriteIOPSDevice`：对象数组，可选。** 配置设备读／写操作速率上限。每项必须包含 `major`、`minor`（`int64`）和 `rate`（`uint64`），表示设备 I/O 操作速率。

> **译注：** Bps 限制每秒传输多少字节，IOPS 限制每秒多少次操作，权重则决定竞争时的相对份额；三者不同。原例的读限制 600 字节/秒非常低，只是演示数值。
''')
add('configLinuxHugePageLimits', '大页限制', '''
**`hugepageLimits`：对象数组，可选，位于 `linux.resources`。** 对应 hugetlb 控制器，用来限制 HugeTLB 的预留量（支持时）或实际使用量（在缺页时记账）。

默认情况下，若内核支持预留记账，本字段指定大页尺寸和 HugeTLB 预留限制：在预留时，以及访问未预留的 HugeTLB 内存发生缺页时，执行限制检查。若内核不支持，则应回退到缺页记账，在缺页实际使用 HugeTLB 内存时检查限制。

预留限制优于缺页限制，因为它在预留操作时（例如 `mmap` 或共享内存分配）就执行检查；已事先成功预留的内存不会因该页资源不足而在稍后导致 SIGBUS。这样应用更容易改用普通内存等替代方案。

使用缺页记账时，管理员必须准确掌握系统所有任务的 HugeTLB 用量，并保证有足够页面满足全部请求，才可能避免 SIGBUS；对于超额承诺系统，实际上几乎无法避免这种风险。详见内核 HugeTLB 文档。

每项包含：

- **`pageSize`：字符串，必填。** 大页大小，格式为 `<size><unit-prefix>B`，例如 `64KB`、`2MB`、`1GB`。必须与对应控制文件中的 `<hugepagesize>` 匹配。支持预留时，路径为 `/sys/fs/cgroup/hugetlb/hugetlb.<hugepagesize>.rsvd.limit_in_bytes`；否则为 `/sys/fs/cgroup/hugetlb/hugetlb.<hugepagesize>.limit_in_bytes`。单位前缀按 1024 进制解析：1KB=1024 字节，1MB=1048576 字节。
- **`limit`：`uint64`，必填。** 对应页大小的 HugeTLB 预留量或用量上限，单位字节。

> **译注：** 这里是 HugeTLB 专用大页，不是说所有内存都会自动变成大页。原文 `shget` 疑为 `shmget` 的拼写错误；本译文在正文中按“共享内存分配”表达。
''')
add('configLinuxNetwork', '网络资源控制', '''
**`network`：对象，可选，位于 `linux.resources`。** 对应 cgroup 的 `net_cls` 和 `net_prio` 子系统，详见对应内核文档。

- **`classID`：`uint32`，可选。** 给此 cgroup 的网络数据包标记的网络类别标识。
- **`priorities`：对象数组，可选。** 指定来自此组进程、经不同接口发出系统的流量优先级。每项包含：
  - **`name`：字符串，必填。** 运行时网络命名空间中的接口名。
  - **`priority`：`uint32`，必填。** 对该接口应用的优先级。

> **译注：** 这里既不是前面的 `netDevices`（移动网卡），也不是 `namespaces` 中的 `network`（隔离网络栈）。`net_cls`、`net_prio` 是 v1 控制器；`classID` 本身不是带宽数值。
''')
add('configLinuxPIDS', '任务数量（PIDs）', '''
**`pids`：对象，可选，位于 `linux.resources`。** 对应 pids 控制器，详见内核 pids 文档。

- **`limit`：`int64`，可选。** cgroup 内允许的最大任务数。`-1` 表示不限制，对应 `max`。

从内核角度，`0` 也是 pids 控制器合法的限制值。即使表面看起来没有意义，运行时仍**应当**将其视为合法值。

> **译注：** 内核 task 计数也包含线程，不只是你看到的独立程序数量。`0` 不表示“不限制”，也不是要求立刻杀掉所有已有任务；它会影响新任务的创建。
''')
add('configLinuxRDMA', 'RDMA', '''
**`rdma`：对象，可选，位于 `linux.resources`。** 对应 rdma 子系统，详见内核 RDMA 控制器文档。

键是要限制的设备名，值是含以下字段的对象：

- **`hcaHandles`：`uint32`，可选。** cgroup 中允许的最大 `hca_handles` 数量。
- **`hcaObjects`：`uint32`，可选。** cgroup 中允许的最大 `hca_objects` 数量。

每项**必须至少**指定其中一个字段，也**可以**同时指定。

> **译注：** RDMA 是远程直接内存访问；HCA 指主机通道适配器。这里限制相关硬件资源的句柄和对象，不是普通 TCP 连接数。
''')
add('configLinuxUnified', '统一层级（Unified）', '''
**`unified`：对象，可选。** 允许设置、修改容器的 cgroup v2 参数。映射中的每个键都对应统一层级中的一个控制文件。

OCI 运行时**必须**确保目标 cgroup 所需控制器已经启用。即使运行时不认识某项配置，也**必须**将它写入相应文件；如果引用的控制器不存在或无法启用，运行时**必须报错**。

如果 v2 层级启用了某个控制器，但用户提供的是对应 v1 控制器格式的配置，运行时**可以**尝试转换；无法转换时**必须报错**。

> **译注：** 本节虽然在原文中是二级标题，实际配置位置仍是 `linux.resources.unified`。它相当于把字符串直接写到 cgroup v2 控制文件。例如原例 `io.max` 为两台设备各设置读带宽和写 IOPS 上限；JSON 中的 `\\n` 表示字符串内部换行。
''')
add('configLinuxIntelRdt', 'Intel 资源管理技术（IntelRdt）', '''
**`intelRdt`：对象，可选，位于 `linux`。** 表示 Intel Resource Director Technology（资源管理技术）。

若设置，运行时**必须**将容器进程 PID 写入已挂载 `resctrl` 伪文件系统中适当子目录的 `tasks` 文件；子目录由 `closID` 指定。如果运行时挂载命名空间中没有已挂载的 `resctrl`，**必须报错**。若未设置 `intelRdt`，运行时**不得**操作任何 `resctrl` 伪文件系统。

| 字段 | 类型／要求 | 含义 |
| --- | --- | --- |
| `closID` | 字符串，可选 | RDT 服务类别 CLOS 的标识；特殊值 `/` 要求将容器放入默认 CLOS，即 resctrl 根目录 |
| `l3CacheSchema` | 字符串，可选 | L3 缓存 ID 与容量位掩码 CBM 的配置；应以 `L3:` 开头且不应包含换行 |
| `memBwSchema` | 字符串，可选 | 各 L3 缓存 ID 对应的内存带宽配置；必须以 `MB:` 开头且不得含换行 |
| `schemata` | 字符串数组，可选 | 写入 resctrlfs 中 `schemata` 文件的配置；一个元素表示一行，元素值不得包含换行 |
| `enableMonitoring` | 布尔值，可选 | 启用容器 resctrl 监控 |

参数**必须**按以下规则处理：

1. `l3CacheSchema` 和 `memBwSchema` 都设置时，两者必须写入相应子目录的 `schemata` 文件，先写前者，再写后者。只设置一个时，必须写入所设置的值。
2. 设置 `schemata` 时，必须将其内容写入同一文件；若同时设置了前两项，`schemata` 必须最后写入。
3. 三项都未设置时，不得写任何 `resctrl` 下的 `schemata` 文件。
4. 未设置 `closID` 时，必须使用 `start` 操作的容器 ID，并创建 `<container-id>` 目录。
5. 设置了 `closID`，且三项配置至少有一项设置时：目录不存在必须创建；目录已存在则必须比较 `l3CacheSchema` 和／或 `memBwSchema` 与已有 `schemata` 内容，不一致必须报错。
6. 设置了 `closID`，但三项配置均未设置时：必须检查预配置的同名目录；存在则将容器加入该 CLOS，不存在必须报错。
7. 未指定 `closID` 且子目录由运行时创建时，删除容器必须删除该子目录。
8. 指定了 `closID` 或子目录并非由该运行时创建时，删除容器不得删除该子目录。
9. 启用 `enableMonitoring` 时，必须为容器创建独立 MON 组，以容器 ID 命名，路径是对应 CTRL_MON 组（`closID` 或容器 ID）下的 `mon_groups/<container-id>/`。删除容器后必须删除该 MON 组；创建失败（例如达到 MON 组数量上限）必须报错。

**原文版本说明：** runtime-spec v1.1.0～v1.2.1 的 `enableCMT`、`enableMBM` 在 v1.3.0 被统一的 `enableMonitoring` 替代。旧字段语义模糊，没有已知实现；硬件也不支持逐项选择性启用监控功能，旧设计还增加了扩展新监控功能的复杂度，却无明确收益。

**原文例子说明：** 假设双插槽机器有两个 L3 缓存（默认 CBM 为 0x7ff，即 11 位）、八个 L2 缓存（默认 CBM 为 0xFF，即 8 位），最小内存带宽为 10%，粒度为 10%。例中任务可使用插槽 0 的 L3 高 7/11 部分、插槽 1 的 L3 低 5/11 部分；插槽 0 的 L2 低 4/8 部分（未展示插槽 1）；内存带宽最多为插槽 0 的 20%、插槽 1 的 70%。

> **译注：** 这是缓存与内存带宽的硬件资源管理，不是 `memory.limit` 的内存容量限制。上面的“已有目录比较规则”按原文保留；原文该句只明确列出 `l3CacheSchema`／`memBwSchema`，不要据此自行补出对通用 `schemata` 的额外规范要求。
''')
add('configLinuxMemoryPolicy', '内存分配策略', '''
**`memoryPolicy`：对象，可选。** 为容器设置 NUMA 内存策略，详见 `set_mempolicy(2)`。

- **`mode`：字符串，必填。** 可用值：`MPOL_DEFAULT`、`MPOL_BIND`、`MPOL_INTERLEAVE`、`MPOL_WEIGHTED_INTERLEAVE`、`MPOL_PREFERRED`、`MPOL_PREFERRED_MANY`、`MPOL_LOCAL`。
- **`nodes`：字符串，可选。** 用于构造传给 `set_mempolicy(2)` 的 nodemask 的内存节点列表。用逗号分隔、连字符表示范围，例如 `0-3,7` 表示 0、1、2、3、7。部分模式要求不提供节点，例如 `MPOL_DEFAULT`、`MPOL_LOCAL`；其他模式要求至少一个节点，例如 `MPOL_BIND`、`MPOL_INTERLEAVE`。具体见手册。
- **`flags`：字符串数组，可选。** 传给 `set_mempolicy(2)` 的标志，可用值为 `MPOL_F_NUMA_BALANCING`、`MPOL_F_RELATIVE_NODES`、`MPOL_F_STATIC_NODES`。

> **译注：** NUMA 机器的不同 CPU 与不同内存节点之间访问成本不同，本项决定内存如何选节点分配，不是限制分配多少字节。原文示例在 `nodes` 后缺逗号、`flags` 后多了尾逗号。先给出仅修正逗号的版本，再保留原例供对照。

修正后的示例：

```json
{"linux":{"memoryPolicy":{"mode":"MPOL_INTERLEAVE","nodes":"2-3","flags":["MPOL_F_STATIC_NODES"]}}}
```
''')
add('configLinuxSysctl', '内核参数（Sysctl）', '''
**`sysctl`：对象，可选。** 允许在运行时为容器修改内核参数，详见 `sysctl(8)`。

> **译注：** 对象的键是参数名，值是字符串。原例 `net.ipv4.ip_forward = "1"` 开启 IPv4 转发，`net.core.somaxconn = "256"` 设置监听连接积压队列相关上限。并非所有内核参数都按 namespace 隔离，不能认为任意 sysctl 修改都只影响容器。
''')
add('configLinuxSeccomp', '系统调用过滤（Seccomp）', '''
Seccomp 是 Linux 内核提供的应用沙箱机制。可以为匹配的系统调用指定处理动作，还可以根据系统调用参数的值进行匹配，详见内核 Seccomp 文档。

动作、架构、比较运算符使用字符串，名称与 libseccomp 的 `seccomp.h` 定义一致，运行时将其转换为相应值。

**`seccomp`：对象，可选。** 配置字段如下：

- **`defaultAction`：字符串，必填。** 默认动作，允许值与 `syscalls[].action` 相同。
- **`defaultErrnoRet`：`uint`，可选。** 返回的 errno 代码。`SCMP_ACT_ERRNO`、`SCMP_ACT_TRACE` 等动作允许指定该值；若对不支持 errno 的动作设置此项，运行时必须输出错误并失败。默认 `EPERM`。
- **`architectures`：字符串数组，可选。** 系统调用架构。原文按 libseccomp v2.6.0 列出以下常量：

```text
SCMP_ARCH_X86          SCMP_ARCH_X86_64       SCMP_ARCH_X32
SCMP_ARCH_ARM          SCMP_ARCH_AARCH64
SCMP_ARCH_MIPS         SCMP_ARCH_MIPS64       SCMP_ARCH_MIPS64N32
SCMP_ARCH_MIPSEL       SCMP_ARCH_MIPSEL64     SCMP_ARCH_MIPSEL64N32
SCMP_ARCH_PPC          SCMP_ARCH_PPC64        SCMP_ARCH_PPC64LE
SCMP_ARCH_S390         SCMP_ARCH_S390X
SCMP_ARCH_PARISC       SCMP_ARCH_PARISC64
SCMP_ARCH_RISCV64      SCMP_ARCH_LOONGARCH64  SCMP_ARCH_M68K
SCMP_ARCH_SH           SCMP_ARCH_SHEB
```

- **`flags`：字符串数组，可选。** 传给 `seccomp(2)` 的标志，可用值：`SECCOMP_FILTER_FLAG_TSYNC`、`SECCOMP_FILTER_FLAG_LOG`、`SECCOMP_FILTER_FLAG_SPEC_ALLOW`、`SECCOMP_FILTER_FLAG_WAIT_KILLABLE_RECV`。
- **`listenerPath`：字符串，可选。** 使用 `SCMP_ACT_NOTIFY` 时，运行时通过此 UNIX 域套接字路径发送“容器进程状态”数据。套接字必须使用 `AF_UNIX` 域、`SOCK_STREAM` 类型；每个连接必须恰好发送一个状态，不能复用连接，发送后必须关闭。发送失败必须报错。不使用 `SCMP_ACT_NOTIFY` 时忽略此字段。运行时通过 `SCM_RIGHTS` 发送文件描述符，并在状态的 `fds` 数组中记录其名称：必需名称 **`seccompFd`**（字符串）对应 seccomp 系统调用返回的文件描述符。
- **`listenerMetadata`：字符串，可选。** 传给 seccomp agent 的不透明数据，放在容器进程状态的 `metadata` 字段。未设置 `listenerPath` 时不得设置此字段。
- **`syscalls`：对象数组，可选。** 系统调用匹配规则。虽然可选，但部分默认动作没有规则就不实用：例如默认 `SCMP_ACT_KILL` 且数组为空或省略时，容器进程第一次系统调用就会被内核终止。

`syscalls` 的每项包含：

| 字段 | 类型／要求 | 含义 |
| --- | --- | --- |
| `names` | 字符串数组，必填 | 系统调用名称，必须至少有一项 |
| `action` | 字符串，必填 | 匹配时采取的动作，常量见下方 |
| `errnoRet` | `uint`，可选 | 该规则的 errno 返回值；规则与 `defaultErrnoRet` 相同，默认 `EPERM`，对不支持的动作设置时必须报错并失败 |
| `args` | 对象数组，可选 | 对系统调用参数值的匹配条件 |

原文列出的动作常量（libseccomp v2.6.0）：

```text
SCMP_ACT_KILL
SCMP_ACT_KILL_PROCESS
SCMP_ACT_KILL_THREAD
SCMP_ACT_TRAP
SCMP_ACT_ERRNO
SCMP_ACT_TRACE
SCMP_ACT_ALLOW
SCMP_ACT_LOG
SCMP_ACT_NOTIFY
```

`args` 每项包含：

| 字段 | 类型／要求 | 含义 |
| --- | --- | --- |
| `index` | `uint`，必填 | 系统调用参数的索引 |
| `value` | `uint64`，必填 | 参数比较值 |
| `valueTwo` | `uint64`，可选 | 参数比较所需的第二个值 |
| `op` | 字符串，必填 | 比较运算符 |

原文列出的比较运算符：`SCMP_CMP_NE`、`SCMP_CMP_LT`、`SCMP_CMP_LE`、`SCMP_CMP_EQ`、`SCMP_CMP_GE`、`SCMP_CMP_GT`、`SCMP_CMP_MASKED_EQ`。

> **译注：** 这些运算符分别对应不等、小于、小于等于、等于、大于等于、大于、按掩码比较。常用动作 `ALLOW` 放行，`ERRNO` 让调用返回错误，`KILL_PROCESS` 终止进程，`NOTIFY` 交给用户态处理。`architectures` 是系统调用 ABI，不是选择容器镜像的 CPU 平台。原例默认放行，仅让匹配到的 `getcwd`、`chmod` 返回错误，不是“只允许这两个调用”。
''')
add('containerprocessstate', '容器进程状态', '''
容器进程状态是通过 UNIX 套接字传递的数据结构。运行时**必须**把状态序列化为 JSON，作为普通负载发送；文件描述符**必须**通过 `SCM_RIGHTS` 发送。

运行时**可以**使用多个 `sendmsg(2)` 调用发送这些数据；若使用多个调用，文件描述符**必须只在第一次调用中发送**。

| 字段 | 类型／要求 | 含义 |
| --- | --- | --- |
| `ociVersion` | 字符串，必填 | 此状态符合的 OCI Runtime Specification 版本 |
| `fds` | 数组，可选 | 已传递文件描述符的名称字符串数组；名称索引必须与 `SCM_RIGHTS` 中描述符索引对应 |
| `pid` | `int`，必填 | 从运行时视角看到的容器进程 PID |
| `metadata` | 字符串，可选 | 不透明元数据 |
| `state` | 容器状态对象，必填 | `runtime.md` 定义的容器状态 |

下面原例在 `SCM_RIGHTS` 中传递一个 `seccompFd`。

> **译注：** 不能只在 JSON 中写一个文件描述符数字就完成跨进程传递。真正传递描述符用 `SCM_RIGHTS`；JSON 的 `fds` 只是为它们标注名字。这里的 `pid` 也不一定等于容器内看到的 PID。
''')
add('configLinuxRootfsMountPropagation', '根文件系统的挂载传播', '''
**`rootfsPropagation`：字符串，可选。** 设置 rootfs 的挂载传播行为，允许 `shared`、`slave`、`private`、`unbindable`。

peer group（对等组）是一组相互传播事件的 VFS 挂载。嵌套容器是指在已有容器内启动的容器。

- **`shared`：** rootfs 挂载属于一个新的对等组。后续相关挂载（例如嵌套容器）也会属于该对等组，向 rootfs 传播事件。注意，这**不意味着与宿主机共享**。
- **`slave`：** rootfs 接收来自宿主机的挂载传播事件，例如宿主机新增挂载可在容器中出现；反方向不传播。
- **`private`：** rootfs 不接收宿主机挂载传播事件，嵌套容器中的后续挂载与宿主机及 rootfs 隔离，即使嵌套容器的 `rootfsPropagation` 为 `shared`。
- **`unbindable`：** 类似 private，但该挂载不能被 bind-mount（绑定挂载）。

更多信息见内核 Shared Subtrees 文档。

> **译注：** 这里传播的是挂载／卸载事件，不是复制文件内容，也不是设置文件读写权限。上述描述保留原文的容器场景简化；实际传播还取决于具体挂载的 peer/master 关系。
''')
add('configLinuxMaskedPaths', '屏蔽路径', '''
**`maskedPaths`：字符串数组，可选。** 在容器内遮蔽列出的路径，使其不可读取。所有值**必须**是容器命名空间内的绝对路径。

> **译注：** 原例屏蔽 `/proc/kcore`。屏蔽是让容器无法读取目标内容，不是要求删除宿主机上的对应文件。
''')
add('configLinuxReadonlyPaths', '只读路径', '''
**`readonlyPaths`：字符串数组，可选。** 将列出的容器内路径设为只读。所有值**必须**是容器命名空间内的绝对路径。

> **译注：** 原例是 `/proc/sys`。只读通常仍可读取；与上一节“屏蔽读取”不同。
''')
add('configLinuxMountLabel', '挂载安全标签', '''
**`mountLabel`：字符串，可选。** 为容器中的挂载设置 SELinux 安全上下文。

> **译注：** 这是 SELinux 的访问控制标签，不是挂载点名称，也不是普通 UID/GID 或文件权限位。下面原例是一个包含用户、角色、类型及安全级别／类别的 SELinux 上下文字符串。
''')
add('configLinuxPersonality', 'Linux 执行个性（Personality）', '''
**`personality`：对象，可选。** 设置 Linux 执行个性，详见 `personality(2)`。许多相关选项已经过时、很少使用，部分还会降低安全性，所以本规范只支持可用选项中的一小部分。

- **`domain`：字符串，必填。** 执行域，可选值是 `LINUX`、`LINUX32`。`LINUX32` 会让 `uname` 系统调用报告 32 位 CPU 类型，例如 `i686`。
- **`flags`：字符串数组，可选。** 附加标志。当前没有受支持的标志值。

> **译注：** 这是进程的兼容性行为设置，不是 CPU 模拟器。仅指定 `LINUX32` 不会自动让任意架构的程序在机器上运行。
''')

# Extract original sections and keep every original fenced example verbatim.
heading = re.compile(r'^(#{1,4}) (.+)$', re.M)
matches = list(heading.finditer(SOURCE))
groups = []
for i, m in enumerate(matches):
    raw_title = m.group(2)
    a = re.search(r'<a name="([^"]+)"\s*/>', raw_title)
    title = re.sub(r'<[^>]+>', '', raw_title).strip()
    if title == 'Example' or m.group(1) == '####':
        continue
    key = a.group(1) if a else title
    groups.append((key, m.start(), title))
refs_at = SOURCE.index('\n[cgroup-v1]:')
lookup = {}
for i, (key, start, title) in enumerate(groups):
    end = groups[i+1][1] if i+1 < len(groups) else refs_at
    lookup[key] = SOURCE[start:end].strip()
assert set(lookup) == {k for k, _, _ in SECTIONS}, (set(lookup), {k for k, _, _ in SECTIONS})
missing_fields = {}
for key, _, translation in SECTIONS:
    names = re.findall(r'\*\*`([^`]+)`\*\*', lookup[key])
    missing = [name for name in names if not all(part.strip() in translation for part in name.split(','))]
    if missing:
        missing_fields[key] = missing
assert not missing_fields, missing_fields

css = '''
:root{color-scheme:light;--ink:#172b3a;--muted:#566879;--blue:#1261a0;--line:#d9e2eb}
*{box-sizing:border-box}body{margin:0;color:var(--ink);background:#f5f7fa;font:17px/1.85 system-ui,"Microsoft YaHei",sans-serif}
nav{position:fixed;inset:0 auto 0 0;width:280px;overflow:auto;padding:24px 20px;border-right:1px solid var(--line);background:white;font-size:14px}
nav a{display:block;padding:4px 0;text-decoration:none}a{color:var(--blue)}main{max-width:1100px;margin-left:280px;padding:36px 52px 80px;background:white;min-height:100vh}
h1{font-size:32px;line-height:1.4}h2{font-size:26px;margin-top:0;border-bottom:2px solid var(--line);padding-bottom:12px;line-height:1.5}section{padding-top:32px;margin-top:24px;scroll-margin-top:12px}p{margin:14px 0}
pre{background:#f0f4f8;padding:18px;overflow-x:auto;border-radius:8px;font-size:14px;line-height:1.6}code{font-family:Consolas,monospace;overflow-wrap:anywhere}p code,li code,td code{background:#eef3f7;padding:2px 4px;border-radius:3px}
table{border-collapse:collapse;width:100%;font-size:15px;margin:18px 0}th,td{border:1px solid var(--line);padding:9px 12px;text-align:left;vertical-align:top}th{background:#edf3f9}
blockquote{margin:22px 0;border-left:4px solid #2c81b8;padding:4px 18px;background:#eff7fc;font-size:16px}
details{margin:20px 0;color:var(--muted)}summary{cursor:pointer;font-weight:600}details pre{white-space:pre-wrap;overflow-wrap:anywhere}.meta{color:var(--muted);font-size:14px}.example{font-size:16px;color:var(--muted)}
@media(max-width:900px){nav{position:static;width:auto;max-height:280px;border-bottom:1px solid var(--line)}main{margin:0;padding:24px 18px}table{display:block;overflow:auto}}
@media print{nav,details{display:none}main{margin:0;max-width:none;padding:0}body{font-size:11pt;background:white}section{break-before:auto}pre{white-space:pre-wrap}h2{break-after:avoid}}
'''
parts = ['<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>OCI Linux 容器配置 · 中文翻译与解释</title><style>'+css+'</style></head><body><nav><strong>章节目录</strong>']
for i, (key, title, _) in enumerate(SECTIONS, 1):
    parts.append(f'<a href="#s{i}">{i}. {html.escape(title)}</a>')
parts.append('<a href="#references">原文引用与许可证</a></nav><main><h1>OCI Linux 容器配置<br>中文翻译与解释</h1>')
source_url = f'https://github.com/opencontainers/runtime-spec/blob/{SHA}/config-linux.md'
parts.append(f'<p class="meta">来源：<a href="{source_url}">opencontainers/runtime-spec / config-linux.md</a><br>固定提交：<code>{SHA}</code> · 整理日期：2026-12-10</p>')
parts.append(MD.render('''
本文按原文顺序覆盖全部正文章节，翻译字段、类型、约束和行为；英文原文及原始示例可逐节对照。长句拆分、部分字段改成表格以方便阅读，补充理解统一标为“译注”，不属于 OCI 的规范要求。

**术语约定：** MUST＝必须，MUST NOT＝不得，SHOULD＝应当，SHOULD NOT＝不应当，MAY＝可以；REQUIRED＝字段必填，OPTIONAL＝字段可选。可选字段不代表写了以后可以忽略其约束。`uint32`、`uint64` 是指字段取值范围，JSON 本身不会写这些类型名。

**阅读位置：** `namespaces`、`uidMappings`、`seccomp` 等位于 `linux` 下；设备访问列表、内存、CPU、I/O、HugeTLB、网络资源、pids、rdma 和 `unified` 位于 `linux.resources` 下。例子多数是 JSON 片段，不是完整 `config.json`，不能直接当作独立文件运行。

**来源与修改声明：** 原文为 Open Container Initiative runtime-spec 项目内容，按 Apache License 2.0 提供。Copyright 2015 The Linux Foundation。此文件是非官方中文翻译，增加了教学注释、目录、排版及标明的示例纠错。原文快照、提交号和 LICENSE 随译文保存在同一目录。`main` 分支会变化，本译文以以上固定提交为准。
'''))
total_examples = 0
for i, (key, title, text) in enumerate(SECTIONS, 1):
    original = lookup[key]
    parts.append(f'<section id="s{i}"><h2>{i}. {html.escape(title)}</h2>')
    parts.append(MD.render(text))
    examples = re.findall(r'^```([^\n]*)\n(.*?)^```', original, re.M | re.S)
    for lang, code in examples:
        total_examples += 1
        parts.append('<p class="example">原文示例／代码（原样保留）</p><pre><code>'+html.escape(code)+'</code></pre>')
    parts.append('<details><summary>展开本节英文原文</summary><pre>'+html.escape(original)+'</pre></details></section>')
parts.append('<section id="references"><h2>原文引用与许可证</h2><p><a href="config-linux.md">英文原文快照</a> · <a href="LICENSE">Apache License 2.0 全文</a></p>')
parts.append('<ul>')
for label, url in re.findall(r'^\[([^\]]+)\]:\s*(\S+)', SOURCE, re.M):
    parts.append(f'<li><a href="{html.escape(url, quote=True)}">{html.escape(label)}</a></li>')
parts.append('</ul>')
parts.append(f'<p>相关规范：<a href="https://github.com/opencontainers/runtime-spec/blob/{SHA}/config.md">通用配置</a> · <a href="https://github.com/opencontainers/runtime-spec/blob/{SHA}/runtime.md">运行时行为与状态</a> · <a href="https://github.com/opencontainers/runtime-spec/blob/{SHA}/glossary.md">术语表</a></p>')
parts.append('</section></main></body></html>')
out = BASE / 'OCI-Linux-容器配置-中文翻译.html'
out.write_text('\n'.join(parts), encoding='utf-8')
source_examples = len(re.findall(r'^```[^\n]*\n.*?^```', SOURCE, re.M | re.S))
assert total_examples == source_examples
report = {'sections': len(SECTIONS), 'original_code_blocks_preserved': total_examples, 'source_code_blocks':source_examples, 'revision':SHA,'output':str(out),'bytes':out.stat().st_size}
(BASE/'verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=False))
