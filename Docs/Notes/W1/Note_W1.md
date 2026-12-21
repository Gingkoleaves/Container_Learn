# W1：Linux 容器机制 + Go 起步（11/02–11/08）

基础了解和初步实践

## L1：CS695 第 11 讲

先看 [视频：Containers](https://www.youtube.com/watch?v=4BG-hE72r_I)，配合 [20 页幻灯片](https://www.cse.iitb.ac.in/~mythili/virtcc/slides_pdf/11-containers.pdf)。预算 2h：画出进程、Namespace、资源控制与 Runtime 的关系；视频不用反复刷，遇到具体疑问再回看。

### 01-intro

关注虚拟化和云：介绍了cloud的诸多优点，Hypervisor/VMM，介绍了(host)hypervisor和虚拟层次上的hardward-full-para三种virtualization

### 02-OS-review

复习OS：进程的概念和context、内存图像、虚拟存储和分页、用户态和内核态转化、int/trap处理和io处理

### 03-vmm

讨论VMM的定义，cpu、存储和IO虚拟化的方式

cpu虚拟化：VMM为VM复用主机提供基础，在VM间切换并对guestos做权限隔离

guest-app、guest-os和VMM的特权由低到高。分两路讨论：从guest-app发出的系统调用命令先到VMM，然后被转发到guest-os处理，之后guest-os调用iret回到VMM再ret会guest-app；从guest-os发出的特权命令到VMM例如修改寄存器】，VMM模拟后返回guest-os

Trap and emulate 的软件VMM 可能遇到问题：guest-os检测到CurrentPrivilegeLevel不对可能拒绝运行、部分特权指令在不同特权级运行行为不同，导致VMM接收不到trap无法介入模拟。这是因为OS天生假设自己在最高特权级运行,没有防御降权运行；另外对于x86本身不容易虚拟化，因为虚拟化的关键条件是敏感指令全部trap，但是x86不满足[部分指令在ring1时不trap，在ring0时trap；或者动作不一致]

> Popek Goldberg theorem
> Sensitive instruction = changes hardware state
> Privileged instruction = runs only in privileged mode
> Traps to ring 0 if executed from unprivileged rings
> In order to build a VMM efficiently via trap-and-emulate method, sensitive instructions should be a subset of privileged instructions

早期的解决办法是扫描os的source-code替换敏感但不特权的指令为等效特权指令，有静态替换和执行时替换两种方式；后期intel在硬件中引入VMX模式[支持Root/Non-root，分别维护ring0-3]，并用VMCS控制在Non-root中的行为，例如什么事件[访问寄存器、IO、执行指令等]导致硬件触发VM-Exit指令从Non-root切换到Root

存储虚拟化：如何处理gva、gpa、hpa
guest和host-os/VMM分别维护页表，负责gva->gpa、gpa->hpa；考虑MMU使用哪个页表，实际实现中有两种方法：shadow-pagetable指hypervisor维护从gva到hpa的直接映射[困难在于跟踪guest-os的页表变化，通过VM-exit实现每次尝试修改guest-os页表就修改shadow页表]和ExtendedPageTables[CPU硬件完成两阶段页表转换，考虑GPA页表项也需要查找HPA，开销在于嵌套的EPT查找]

> 注意！Host-CR3和VMCS的EPTP并不相同
> Host CR3 用于 Hypervisor 自己执行代码时的虚拟内存转换；EPTP 用于 Guest 执行期间的第二阶段地址转换，是HPA

IO虚拟化：实现方法有Emulation和Direct IO，前者是虚拟设备由VMM模拟返回[通过EPT缺页]，后者分为MMIO方式[建立真实MMIO的EPT映射避免VMCS介入]和DMA方式[复用host的IOMMU或自己维护IOMMU]

> 网卡的MMIO&DMA配合驱动：MMIO写入描述符，描述符给出数据包的地址和长度，设备读取desc后发出dma请求从内存中读取数据块
> 一般地，网卡NIC需要先向IOMMU登记buffer地址[给出buffer的va和length]，然后把return的dma地址写入desc；之后设备使用这个dma地址通过iommu得到主机pa；设备dma时经过iommu得到pa，iommu实际上在限制设备dma能访问的范围
> dma可以不使用IOMMU，此时交给设备的desc中就是pa
> 在VMM下，guest-os一般不能修改IOMMU，只能复用host已经建立的iommu；如果vmm提供了vIOMMU，则维护IOVA->GPA，之后通过shadow-IOMMU[host根据IOVA->GPA和GPA->HPA修改IOVA->HPA]或Nested-IOMMU[iommu可以使用两张页表]
> vIOMMU 参与 DMA 映射的配置过程，而不是每次 DMA 的实际数据传输过程:实际上NIC只经过真实IOMMU，vIOMMU只是用于控制的抽象
> IOMMU还可以根据dma的请求设备，使用不同的映射；甚至可以根据VM不同使用不同的映射[一个PF虚拟出多个VF]

### 04-hwvirt

考虑cpu虚拟化，在之前描述的trap-and-emulate软件VMM之外，大量VMM使用硬件支持[例如VMX]实现，例如KVM作为内核软件可以switch cpu mode from non-VMX to VMX mode，上层应用软件QEMU利用KVM的api实现VM

libvirt是管理hypervisor[QEMU-KVM]的工具集,安装后开机自启作为daemon-process，在收到开启VM请求后解析XML配置文件，拉起QEMU进程启动虚拟机

QEMU是用户态进程[一个QEMU进程对应一个VM]，KVM暴露为一个设备/dev/kvm，qemu通过ioctl与kvm通信；qemu为每个vCPU创建一个thread，并登记/dev/kvm为一个fd，对这个fd执行ioctl返回vm的fd，在每个vCPU的thread内用vm-fd初始化vCPU获得vCPU的fd；通过这些kvm-fd[创建vm]、vm-fd[配置虚拟机内存设置、创建vCPU]、vCPU-fd[运行代码]发送ioctl来控制对应组件

![QEMU/KVM operation](image.png)

VMX-mode的启动和退出通过一些特殊指令进行，会在host和guest-os间切换context和pagetable，这由硬件VMCS负责存储
VMCS是KVM在vCPU初始化时分配的内存，保存host-cpu-context、guest-cpu-context、导致vm-exit的指令和事件、退出信息等，只在kernel-mode的KVM下可以访问，qemu不可访问；kvm将VMCS 记录的退出原因（Exit reason）通过 kvm_run 结构体传递给用户态的 QEMU

VMX对guest-os的管理：根据VMCS控制敏感动作、KVM模拟硬件，guest-os运行中外部中断来临时，先退出到kvm判断是给宿主机 还是guest的，如果是后者，则进入vm时注入一个虚拟intr

### 05-fullvirt

对于缺少硬件支持的pc，使用dynamiv-binary-translation of OS instruction：guest-os运行在ring-1，VMM-driver运行在ring-0; 以VMWare workstation为例

![架构](image-1.png)
![host和VM共映射一块space做context保存](image-2.png)

full-virt与QEMU/KVM的区别：

- context存储上：context在host和guest的地址空间中都映射；只能通过特殊指令访问的内存
- 特权级上：guest-os在ring1，trap先到ring0的VMM，不行再到host-os；部分特权指令VM-Exit
- 如何trap到VMM：VMM在guest的top-4MB；KVM的VMM不在guest-context中，通过VM-Exit到达

二进制翻译在guest的VMM中Translation-cache[ring1]发生:![VMM逐段翻译OS并在ring1执行](image-3.png)
中断描述符表（IDT）等敏感数据结构，VMM 会在底层维护影子副本并严格控制，当 Guest 试图修改时会触发 trap 并由 VMM 模拟
通过segment段保护VMM：host上cs、ds是flat全部地址空间的，但是guest上ring3看不见vmm，ring1的ds看不见vmm，cs指向vmm，ring0的ds和cs都指向vmm

### 11-container

container共享OS，有不同的fs、进程、库文件等

Linux提供两种重要机制实现container：Namespace和Cgroup，用于用有限的资源隔离进程

Namespace：向进程分配资源的可见性

部分linux system-call只对同一个namespace内的进程产生影响，部分资源只对同一个Namespace内的process可见，每种namespace负责隔离自己的资源；相关的syscall:clone()创建新进程并分配到新namespace，setns()分配到某个命名空间，unshare()创建命名空间，都通过flag指定在什么资源的命名空间上工作，默认继承namespace；/proc/PID/ns说明各资源属于什么命名空间

PID namespace：同一个进程可以在不同PID-namespace中有不同的序号；namespace中的第一个process作为init[回收孤儿进程]不能被本空间内其他进程kill，且当init die时namespace也终止；特别地，PID-namespace在setns()和unshare()时不会改变当前PID的namespace，而是对后续创建的child-process使用新的PID-namespace，这是因为许多程序编写时假定getpid()在進程lifetime內保持不变

Mount namespace：文件系统实际上依赖若干个mount-point构成，mount-namespace控制内部的mount-point是shared/private，前者可以传递给child-process后者不可以；考虑/proc也是mount-point，但如果只使用新的PID-namespace会导致ps时仍然看到parent的进程树[当前child的pid==1，但不是此时ps观察到的pid=1的进程]，所以需要同时setns mount-namespace和挂载新的procfs

network-namespace：通过ip netns add netns1创建，ls /var/run/netns创建，setns()把进程的network-namespace设置为指定命名空间，ip netns exec在指定network-namespace内运行；新创建的network-namespace总是只有回环interface，创建veth-pair连接父子namespace中的端点

> 复习一下计算机网络：tcp/udp负责进程到进程[src和targ端口号]，ip负责主机到主机[ip到ip]、链路层对应路由器[维护路由表【”下一跳ip-网络接口interface“的映射】和arp表【ip到mac】]和交换机[mac地址-port交换机端口]
> 这里的网络接口interface，就是ip link list看到的若干接口：wlan、eth等，对应内核中net_device结构体对象，他们内部实现net_device_ops的操作函数指针，数据帧作为参数调用这些函数来驱使驱动传递数据

Cgroups：限制进程的可使用资源[cpu、memory、etc]

效果是将进程划分为有层级的组，并控制每个组可以使用的资源量[percentage];挂载在/sys/fs/cgroup，在这个目录下创建子目录来进行层级分组，在每个目录[包括这个/sys/fs/cgroup]下生成文件来限制本进程组的资源使用[例如在memory.max中写入1000表示上限1000字节内存使用]，在cgroup.proc中控制进程组包含的进程pid；子进程默认继承父进程的cgroup

> cgroup v1 允许 CPU、Memory、I/O 各自有一棵不同的进程分组树；cgroup v2 要求所有资源控制器共享同一棵进程分组树

container创建需要准备什么：一个namespace、一个cgroup、创建一个root-fs、一个在以上限制下并mount了root-fs的process运行指定任务或shell

考虑container框架，他们提供了上述新建namespace和cgroup的工作：LXC用于运行接近完整的linux环境，Docker只包含依赖库，目的是运行单个应用[具体来说，LXC的pid1是init进程，文件系统是完整linux；Docker的pid1是应用程序，文件系统只包括应用和依赖]

考虑container编排/管理框架，用于管理若干主机上的若干容器：DockerSwarm、k8s[host==node,container==pod【一个network-namespace下的1-2个container】]

## L2：Namespace 官方语义

读 [namespaces(7)](https://man7.org/linux/man-pages/man7/namespaces.7.html) 的 DESCRIPTION、Namespace 类型、/proc/pid/ns 相关部分。随后对照主指南的 unshare 起步命令，分别验证 PID 和 UTS，预算 3h。不要一上来把所有 flags 塞进一个命令，导致不知道是哪层生效。

![Namespace-type](image-4.png)

> Linux 并不是简单地把权限分成 root 和普通用户，而是将许多特权操作拆分成不同的 Capability（能力），作为pcb-cred中与uid/gid并列的字段caps,例如：
>
> - CAP_SYS_ADMIN：允许执行大量系统管理操作,创建namespace一般都需要
> - CAP_NET_ADMIN：允许配置网络接口、路由等网络管理操作。
> - CAP_SYS_TIME：允许修改系统时间。

- TCB下有nsproxy指向每个namespace；namespace中pid1对创建后接入的设备/对象有
- Cgroup-namespace指的是Cgroup文件树下的可见性[当前进程的cgroup根目录]，container不应该看见他的父目录
- IPC-namespace进程间通信的通道/消息队列可见性，如果两个进程处于同一个 IPC Namespace，它们就可以通过相同的 Key 找到同一个消息队列
- Networknamespace隔离socket、路由表和interface、ip地址等
- PID-ns、Mount-namespace前述
- Time-namespace描述不同的时钟偏移[基于realtime-clock]，实现不同进程看到不同的部分系统时钟
- User-namespace隔离用户pcb的uid和gid，即在不同namespace下同一个进程的uid不同权限不同，不需要CAP_SYS_ADMIN就可以创建[创建的user在他的user-namespace中是root]
- UTS-namespace隔离主机名

考虑namespace的api：clone(),setns(),unshare(),ioctl()

- clone()创建新进程，flag如果包含CLONE_NEW\*则同步创建这些namespace，并让这个子进程成为这个新namespace的一员
- setns()把调用进程加入现存的指定的namespace，namespace用fd指定/proc/<\pid>/ns中的一员
- unshare()创建新的namespace[flag指定]并把当前process移入；CLONE_NEWPID例外，自己仍然属于原namespace，但未来创建的子进程都属于新的PID-namespace
- ioctl()多功能

每个进程都有/proc/pid/ns目录包含上述namespace，是对若干文件对象的inode的链接；如果将这些inode mount到其他地方会延长lifetime，打开这些inode为fd也会；对于共享namespace的两个进程，他们对应namespace的两个symbolic-link, stat()得到相同的dev和inode号[这是为了防止vfs缓存hardlink失效]；对某个namespace readlink，得到type:inode-number,通过readlink和stat读取信息

/proc/sys/user下文件描述上述ns的最大数量，例如max_cgroup_namespaces是当前进程的用户在他的namespace下最多创建N个cgroup-namespace[即如果两个进程属于相同的user-namespace则看到相同文件内容]，可被特权进程修改限制；不满足限制进行clone或unshare时报错ENOSPC；init-user-namespace的每个limit default是他的最大线程数，其他user-namespace的限制是MAXINT；各个namespace-limit会沿着user-namespace的创建者进程在它原本的user-namespace中的uid链向上追溯

/proc/self/status中的NSpid标识本进程在各pid命名空间中的pid，从最外层到本层

## L3：文件系统带做

读 [How Container Filesystem Works](https://labs.iximiuz.com/tutorials/container-filesystem-from-scratch) 的 Mount Namespace、Mount Propagation、rootfs/pivot_root 以及 /proc 相关小节；本周只验证挂载视图和 /proc，完整 rootfs 放 W2。预算 3h。

mount-fs只改变mount视图，不改变对应的文件系统内容：unshare新建mount-namespace后在两个namespace都有的mount目录下新建文件，两个mount-namespace都可见这个文件；只有新建mount-point才使两个mount-namespace观察到的文件系统不同

mount-propagation：允许挂载点间传播挂载事件，从新创建的namespace传播回父namespace;即在一个mount目录下mount会传播这个子mount到父mount的peer-group中的mount中

每个mount有一种传播类型：SHARED传播到peer-group中、PRIVATE不传播、SLAVE只允许parent-mount传播到自己、UNBINDABLE不允许bind-mount也不传播；peer-group内都是相同的对象，只是不同的mount实例

mount在属于namespace外，还可以属于某个shared-peer-group，跨ns的mount也可以属于同一个peer-group；peer-gourp有几种方式增加新成员：bind-mount一个shared-mount到某个目录形成的新mount和这个shared-mount在一个peer-group、复制namespace时内部shared的mount被复制后与原mount在同一个peer-group、make-shared一个原有的mount、在原有peer-group下mount子目录时这两个子目录mount够成一个新的peer-group

unshare-cli工具将新建的mount-point的类型默认修改为private，所以不会出现go-programme中unshare后新ns下mount一个子mount-point影响原ns下mount的子mount可见性的情况

pivot-root和chroot：修改进程看到的根目录；chroot不改变host的挂载树，只是解析路径的起点变化；pivot-root修改挂载树[mount-ns]，设置新根并设置旧根在新根下的mount地址，要求新根必须是挂载点、new_root和当前root的parent-mount不能是shared、如果旧根的mount地址是一个mount-point，这个mountpoint不能是shared【为了防止pivot-root调整传播到其他的ns，禁止两个root的父目录是shared-mount，也禁止put-old本人是shared-mount】

peer-group的传播只在父子mount下发生：仅当挂载/卸载事件的目录的父mount是peer-group一员时发生传递；允许stacked-mount，认为是在根目录上mount

然而，pivot-root形成的container缺少kernel模拟的pesudo-fs中/proc和/sys等:

- /proc 需要在unshare时同时创建mount和pid-namespace，同时要unshare --fork bash在新进程新pid-ns中执行bash[不加--fork会直接在启动unshare的进程中进行bash，这样这个进程的pid仍在old-pid-ns中]
- /dev需要提前准备，用mount -t tmpfs构造并mknod创建几个特殊的字符设备/dev/null、zero和random、挂载/dev/pts、shm、mqueue【tmpfs是ramfs】
- /sys用mount -t sysfs填充；在/sys下还需要mount -t cgroup2 到/sys/fs/cgroup并在unshare时加上--cgroup隔离并生成新的cgroup-ns

> unshare --pid 创建新的 PID Namespace，决定后续子进程的 PID 编号及可见性；mount -t proc 将对应的进程视图通过 procfs 暴露给用户程序
> unshare --cgroup 创建新的 Cgroup Namespace，并以调用进程当前所属的 cgroup 作为 Namespace 的根；mount -t cgroup2 在该 Namespace 中建立对应的 cgroupfs 视图，让进程通过文件系统访问以这个节点为根的 cgroup 层级【mount过程中读取了cgroup-ns保存的根并挂载】
> 两种 Namespace 都不需要依靠重新挂载才能生效，但已有的虚拟文件系统挂载不会自动更新为新的根视图

- harden-pesudo-fs：防止container通过/proc和/sys看到宿主信息，对这些敏感文件用readonly和masked；前者通过mount这些文件并限制ro，后者文件则用mount --bind /dev/null，目录用mount tmpfs遮蔽这些文件【通过mount修改可见性只影响mount-ns内，通过chmod会影响其他ns】
- /etc下动态配置文件从host获取并bind mount到container，对于网络链接，unshare需要加上--net和--uts来使用独立的网络栈和主机名

对于提供的rootfs可能不可信：可能某一层是符号链接，则会遍历到image外，这通过openat2系统调用解决，要求路径解析中禁用符号链接并后续用返回的fd[相当于原子完成check和get]操作

在构建container中，常见steps是：准备文件、unshare 若干namespace、修改根目录mount-point为slave/private、把put-oldbind为挂载点、构造若干伪文件系统和符号链接[/proc、/dev、/sys、/etc等]，pivot-root、设置新根为slave并unmount旧根、加载uts/net配置、加固文件系统[readonly/mask]、执行目标程序

> docker程序可以docker volume create创建数据卷[对应一个本地目录]来供容器进行长期存储，docker volume ls列出所有volumes[volume data is always stored in /var/lib/docker/volumes/CONTAINER_ID/_data]；所以对于docker使用bind-mount还是volume实际上区别不大，更多是语义区别而不是技术不同

Overlayfs：多容器共享一份只读文档，分别维护独立的writable层[在启动多个相同镜像container时减少复制rootfs]；将lowerdir只读层、upperdir可写层合并为统一的merged视图供container看

summary：fs和mount-namespace是container和os的核心

## L4：cgroup v2 官方参考

读 [内核文档](https://docs.kernel.org/admin-guide/cgroup-v2.html) 中层级/控制器、CPU、Memory 相关段落，查 cpu.max、cpu.stat、memory.max、memory.events。预算 3h，包含主指南的 systemd scope CPU 实验；内存实验使用同类独立 scope 和有界内存申请程序，保留 OOM 计数/退出状态。

namespace决定进程对各类资源的可见性，control-group决定资源分配；cgroup分为两部分代码/内存对象，core与controller，前者把所有进程组织成层级树【并创建删除cgroup目录】，后者沿着树为每个core分配具体资源

cgroup-v1每种controller可以建立一个树[也可以两个资源controller共享一棵树]，v2全局一棵树[统一进行进程分组]；同进程的不同线程属于一个cgroup，子进程继承父进程cgroup；迁移进程到新的cgroup不影响之前的子进程；对父进程的限制对子树都有效

cgroup是内核的数据结构，不依赖cgroup文件系统的mount与否；mount cgroup让内核把cgroup层级以文件系统的方式暴露给用户态[从当前cgroup-ns的根开始]，从而通过read\write等方式操作内核cgroup；cgroup-ns则是这个内核数据结构的可视性控制，unshare时以当时所在的cgroup为根建立新树：/proc/self/cgroup查看当前cgroup在当前cgroup-ns下的位置；findmnt可以查看mounted的cgroup-fs的根目录挂载在哪，子cgroup-ns无法通过自己的cgroup-fs得知自己的根cgroup是否有父cgroup

每个cgroup在mount的fs内是一个目录，目录下有若干文件对应controller的具体控制

> 为什么unshare后还需要mount cgroup
> 因为unshare只改变了cgroup-ns，但之前的cgroup挂载点没有变，即/proc/self/cgroup 的内容是在读取时根据 cgroup namespace 动态生成的[已经变了]，但已有的 cgroup2 挂载点仍用之前的视图[可以看到当前cgroup-ns外的内容]
> 在新的cgroup-ns执行mount，内核根据当前进程的 cgroup namespace 根节点，确定新挂载的 cgroup2 文件系统的可见根
> 在pivot-root之前需要准备新的cgroup-fs，而这个视图需要与新的cgroup-ns一致，这也是为什么要mount的原因之一【我认为实际上是因为要把这个新的cgroup-ns暴露给用户，才需要mount；因为宿主的cgroup-fs在pivot后就被释放了，没有暴露的风险】

cgroup.controllers 列出本组可用哪些控制器；cat /proc/self/cgroup记录当前进程看到的cgroup路径[hierarchy-ID:controller-list:cgroup-path]，表示在当前cgroup-ns下的路径

cgroup2种，cgroup有类型[cgroup.type查看]：domain[default]、domain-threaded[线程子域的共同资源域，是threaded的父cgroup]、threaded[同进程的线程可以分开控制，thread属于不同的threaded-cgroup]、domain-invaild[无效节点]

> subtree_control：子节点只能在父节点subtree_control中指定的controller上对自己要求
> 父组未在 cgroup.subtree_control 开启的controller，子组绝对无法开启；只要还有任一子组开着，父组就不能关掉
> 非 root 的 domain cgroup，只要自己里面还有活进程，就不能在自己的 cgroup.subtree_control 里开启 domain controller[即当cgroup内有进程时，不能为子cgroup开启资源控制的权限；这是为了避免子cgroup中的进程与父节点自己的内部进程抢夺资源]

委派：容器内的普通管理程序可以管理自己的子cgroup，但是不能突破根cgroup的限制，方法有二：host允许对containerA目录和部分文件的写权限【部分文件是因为不给写权限的那些，不希望被普通用户破坏，如内存上限】；cgroup-ns 配合nsdelegate，在挂载cgroup时启用nsdelegate，允许进程在该ns内修改/sys/kernel/cgroup/delegate内的目录

防逃逸：防止进程把自己移动到本ns外的cgroup，要求非 root 用户迁移进程写 cgroup.procs 时，必须同时对“目标组 cgroup.procs”和“源组与目标组的最近公共祖先的 cgroup.procs”拥有写权限，否则返回 -EACCES；在 namespace 委派下，源和目标必须均对当前 cgroupns 可达，否则返回 -ENOENT。这确保被委派者既不能把外部进程拉进来，也不能把内部进程推出去。

资源分配模型：![四种分配模型](image-5.png)
protection在资源紧张时优先释放protection之外的部分

核心的controller：cpu\memory\io\pid\cpuset\device

![cgroup从V1到v2](image-6.png)

## L5：权限与系统调用限制

查 [capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html) 的概述及 CAP_SYS_ADMIN、CAP_NET_ADMIN；查 [seccomp(2)](https://man7.org/linux/man-pages/man2/seccomp.2.html) 的 filter、no_new_privs 与返回动作。预算 2h，只做概念与配置对应，不要求本周手写完整 BPF filter；实际 deny 对照安排 W2 的 OCI bundle。

把root权利拆分为独立的Capability，允许每个线程单独启用或禁用；更进一步地，为可执行文件支持可执行文件能力，即运行这个可执行文件时的权限；Seccomp-BPF则直接依据syscall、arch和args放行进程

每个线程都维护 5 组Capability-bitmap：Effective当前生效、Permitted允许添加到effective中的权限、Inheritable传递exec时与file的cap做交集的权限、Bounding在exec时允许从文件获得的权限、Ambient运行普通无capa文件时提供的权限；在clone/fork时直接继承父进程的capability-bitmap，在exec时进程bitmap与文件bitmap按位与

可执行文件通过setcap写入信息，有三部分信息：file-permitted[与启动进程的Bounding得到子进程的Permited]，file-Inheritable[与线程的Inheritable做交集进入新进程的permitted]，file-effective[开关，如果1则把所有permitted同步到effective；若0则只把环境ambient同步到effective]

> 文件能力扩展线程capacity的规则：
> P'(ambient) = (file is privileged) ? 0 : P(ambient)
> P'(permitted) = (P(inheritable) & F(inheritable)) | (F(permitted) & P(bounding)) | P'(ambient)
> P'(effective) = F(effective) ? P'(permitted) : P'(ambient)
> P'(inheritable) = P(inheritable) // 保持不变
> P'(bounding) = P(bounding) // 保持不变

![Ruid、Euid、Suid和FSuid](image-7.png)
![为什么需要分离uid：另外Suid用于保存可恢复的uid](image-8.png)

set-user-uid：文件属性，存一个uid，执行时可以让进程的euid变为这个uid

基于capability的权限控制为了兼容基于euid==0的权限控制，在euid变化时自动修改进程的各类capability，Securebits控制uid切换时capbility的变化规则，也影响exec时对file-capa的mask，默认切换uid后清空permited、effective等：![主要开关](image-9.png)

两个重要的能力：CAP_SYS_ADMIN和CAP_NET_ADMIN：CAP_SYS_ADMIN包含大量互不相关的root权力[fs挂载、ns识别、seccomp、ipc等，部分能力被拆分为更细的capability]，标准容器默认任何bitmap都不包含本能力；CAP_NET_ADMIN操作当前network-ns，包括接口配置

![interface在ip路由表、arp表和mac转发表中的作用：不同的接口可能连接不同的网络，而不同网络中可能存在相同的 IP 地址](image-10.png)

创建user-ns并进入后在新的user-ns内获得完整的capability，但只对该user-ns内资源有效

Secure-Computing[seccomp]:限制当前线程做syscall的能力，为进程安装syscall的过滤器；根据seccomp参数输入提供两种工作模式：严格模式只允许调用read/write/exit/sigreturn其他调用直接触发sigkill，Filter-mode允许安装灵活的过滤规则[可以根据syscall-number、调用参数和cpu架构等拦截]；还有两种查询[询问内核是否支持某种过滤结果,查询用户态通知相关的数据结构大小];flag则控制其他选项[记录过滤log、关闭cpu推测、是否通过seccomp返回的fd传递拦截信息]

设置 no_new_privs 标志位：prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0)：保证后续所有 execve() 永远不能通过 suid/sgid 或 file capabilities 获得任何新特权，且不可逆

> 要求调用seccomp的filter前，要么拥有cap_SYS_ADMIN,要么设置了no_new_privs;这是为了防止提权漏洞![官方反例](image-11.png)

BPF（Berkeley Packet Filter）是一种允许用户态程序向内核提交小型程序，并由内核经过检验合法性，在特定位置执行这些程序的机制；BPF 拥有自己的指令集，但比较简单且受到严格限制；两种主要的BPF体系，编程能力不同![cBPF和eBPF](image-12.png)

启用seccomp时，内核将syscall的调用时状态构造为seccomp_data并执行seccomp-BPF判断是否放行每个BPF返回一个32位整数，高16位动作低16位数据，动作按有符号数从小到大标识从最严格到最宽松排列;允许多过滤器叠加，最后添加的最先执行，全部执行后选择最低优先级的动作；在BPF设计上的若干tricks![注意过滤规则](image-13.png)

返回动作中，SECCOMP_KILL_PROCESS优先级最高，直接杀死整个进程、接着是KILL_THREAD杀死线程RET_TRAP向触发线程发送SIGSYS等；最低的action直接允许syscall正常运行；从高到低先不允许运行，暂停并转发给用户态监管程序、记录日志并放行和普通放行

OCI（Open Container Initiative，开放容器倡议）规范容器的接口和格式，包括image/runtime和distribution的规范：配置文件OCI—Bundle的字段、image格式、传输协议的api涉及、容器应当具有的操作函数等

OCI-bundle中process.capabilities字段控制容器能力，linux.seccomp通过写入json规则经过libseccomp父哪一成cBPF程序

## G1：Go 基础

在 [A Tour of Go](https://go.dev/tour/list) 中完成 packages/functions/variables、flow control、pointers/structs/slices/maps，动手做 Loops and Functions、Slices、Maps 等练习。预算 8h；不把“看懂”替代在本地建 module、编译和改错。

一个目录通常是一个包，聚集了相关的函数和变量，通过包名导入和使用；在文件顶部使用package < name >来声明包，同一个目录下应使用相同的包名，同包内可以跨文件使用函数和类型；用方法的首字母大小写表示允许其他包访问/不允许访问；module管理一组包，在目录下的go.mod声明模块名称，并由此import[import路径要从一个模块名开始]，给出go版本和依赖require模块和依赖版本

go的函数参数声明中，类型写在占位符后func(x int) int,并允许返回任意多数的返回值func(x int) (int,int,int),但是要用a,b,c:=接受;不带参数的return返回与声明中同名的局部变量![返回局部变量x,y,但注意这样在函数头上声明的变量，函数体内不能声明同名变量](image-14.png)

var声明变量类型后置[var c1 bool],即可以在包内，也可以在函数内；函数内部可以用:=代替带类型的var声明来声明函数[短变量声明自动判断类型k:=3]，函数外每条语句要以关键字开头，不能这样声明变量；类型转换需要显式转换

go只有for一种循环结构，for i:=0;i<10;i++ {}；初始化和后处理是可选的，不写在for语句中时可以for sum<1000,循环条件也是可省略的，即造成死循环；if语句不需要括号if i<10 {},可以带简短初始化语句但它生命的变量只持续到if语句结束if v:=1 ; v<10 {}；switch语句每个分支末尾自动break，不需要常量或int类型作为switch分支条件，不带条件的switch与switch true等价[即case不依赖switch传入的参数来分支]

defer函数调用语句立即求值但函数调用推迟到它的调用者返回时运行![例](image-15.png)，多次调用defer会把这些函数调用压入栈，caller返回时逐个调用；具体来说，先执行普通语句，然后执行return语句计算返回值，再执行defer语句，最后返回调用者![例](image-16.png)

指针包括指针类型、引用解引用但没有指针运算；结构体声明type Name struct{},允许通过结构体指针直接.X访问属性，字面量可以 属性名:值 来指定部分字段 Vertex{X: 1}；数组var a[2]int{1,2}

切片类型var s[]int = a[:2]与数组原数组同一串数据，slice有length和capacity两个属性，length描述当前长度，capacity表示它底层使用的数组部分长度【可以调节的最右侧-当前左区间边界】，理解为可以把切片在原定数组范围内，左区间边界不可逆地向右侧移动【通过[k:]把左区间边界向右移动k次】，右区间边界可逆地左【通过[:0]把右区间边界移动到左边界】右移动【通过[:k]把右区间移动到相对左区间的第k位上，但是不允许超过原范围】；切片零值nil;make([]int,0,5)创建元素均为零值长度等于5的数组，并返回len=0,cap=5引用该数组的切片；append函数向切片引用的数组追加新元素并返回新对象，在len上增加[当len上有值时覆盖]![例](image-17.png)

> 数组指针!=切片，类型不同，从数组ar创建切片使用 var s = ar[i:j]，

range可以用于for循环，每次迭代返回索引和对应位置上的元素for i:=range make([]int,10)

map：建立映射var m map[string]Vertex建立string到结构体Vertex的映射，make(map[type1]type2)返回一个映射；用delete(map,key)来删除元素，用elem,ok=map[key]来测试某个键是否存在，如果ok==true则存在，ok==false时elem为对应类型的零值

函数可以被短赋值给变量名并使用，可以作为值被返回func adder() func(int) int{}；func可以使用函数体外部的变量，此时叫闭包

Go没有定义类，允许为包内类型定义方法：func(name type1) func-name(args) return-type {name.attr1},后续type1对象可以通过a.func-name()调用方法，相当于把这个a传入函数[值复制]；为类型的指针类型定义方法可以修改变量的值[修改方法的接受者]，且可以直接由类型而不用&来.调用[一般来说，一个给定类型的所有方法应该统一使用值接收者或指针接收者， 而不应混合使用两者]

接口类型type Abser interface{}是若干方法签名，接口类型的变量可以保存实现了这所有方法的类型的值；接口类型的实现是隐式的，不需要为类型implement一个接口类型，只需要实现接口的方法即可![例](image-18.png)；接口的本质是一个(value,type)元组，存储类型和对象，只有两部分都没有，接口才等于 nil[即就算只有类型信息，也可以调用类型的方法；nil接口调用会runtime-error]

指定0个方法的接口类型可以保存任何类型的值，即var i interface{}和var i any【any是别名】；类型断言，对接口i可以通过t:=i.(T)来读取i的T类型值，如果T不是i的类型则panic[还有t,ok:=i.(T)在T是i的type时返回值和true，在T不是i类型时返回T的零值和false]；类型选择允许连续多次多个类型断言，用switch v:=i.(type){case T: default:}的形式在v上得到值且能在case中使用,![v的类型随case变化](image-19.png)注意类型case有严格的缩进对齐要求

定义新类型type p 底层类型，例如type F float64,类型之间仍然需要显式转换；例如type Vertex structure{}是把一个匿名结构体类型赋予名字

Stringer接口要求有String() string方法，允许类型用字符串描述自己，fmt等若干包通过这个interface打印【`fmt` 会调用 Stringer 的方法，但Error接口类型的error方法优先级更高】

error类型是一个接口类型，要求实现Error() string方法；常见设计是方法返回(value,error接口类型)，对error类型调用Error()方法返回nil则表示成功

io包的io.Reader接口表示数据的读取端，实现了Read方法func (T) Read(b []byte) (n int, err error)用数据填充给定的字节切片，并返回填充的字节数和错误值，当数据流结束时返回 io.EOF 错误；一种常见模式是接受一个 io.Reader，向外实现一个io.Reader，以某种方式修改数据流并输出

类型参数用于实现泛型，即把满足约束的类型T作为函数参数的类型：func Index[T comparable](s []T, x T) int表示s是由支持comparable的类型组成的切片【等价于func Index[T interface{ comparable }](x T) {}；此外还有func f[T interface{ ~int | ~string }](x T) {}表示允许以int和string为底层类型的类型】

并发go-routines：go f(x,y,z)启动一个go协程；通道c chan int启动一个int类型的通道【chan本质是指向hchan结构体的指针】，可以使用i := <- c/c<-var1发送和接受值[发送不消耗变量]；通道可以设置容量限制，make(chan int)没有容量限制，发送和接受都没有buffer存储，需要阻塞等待接受/发送，make(chan int,n)有容量限制，缓冲区满了才阻塞[可以用make创建通道、map和切片]

可以close(c)一个通道，接受者接受<-的第二个返回值来检测通道关闭v, ok := <-ch为false表示关闭；for i :=range c不断接受直到关闭，向关闭的channel发值会panic

select{case c<-x:}阻塞当前goroutine直到某个分支可以执行，如果有多个分支同时就绪则随机选择一个，配合通道读取和发送使用，且常配合for死循环使用；![例](image-21.png)

> select 的规则是：检查所有 case，哪个通道准备好了就执行哪个；如果都没准备好，执行 default。 如果没有 default，select 会阻塞等待

go启动使用channel的协程后，注意关闭这个channel[可以在协程内部最后加上close保证协程结束时关闭channel发送端，这样避免主线程死循环读取时，由于协程结束发送，导致一直接受不到，最后所有协程asleep]

互斥锁Mutex保证同时只有一个goroutine访问数据结构，用sync.Mutex的Lock和Unlock方法保护，如果需要返回值则可以用defer Unlock保证在返回后调用unlock ![例](image-23.png)

注意chan、slice和数组的变量声明和初始化，是两步；var m map[int]int只是声明，初始化需要make(map[int]int)

Go 中，主 goroutine 不会自动等待其他 goroutine 执行结束。如果 main() 返回，整个进程就会退出，即使其他 goroutine 还没有执行完；通常有两种等待方式：channel或sync.WaitGroup【等待一个或多个 goroutine 执行结束，后者有Add、Done、Wait三个原语，Done通常用defer来保证在线程函数后执行】
