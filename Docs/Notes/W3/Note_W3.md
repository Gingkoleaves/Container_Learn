# 四、W3：containerd/CRI/Shim + 单机容器网络（11/16–11/22）

## C1：官方文档主线（14h）

先读 [containerd Getting Started](https://github.com/containerd/containerd/blob/main/docs/getting-started.md) 并安装/检查相应组件，预算 3h；再读 [Runtime v2](https://github.com/containerd/containerd/blob/main/docs/runtime-v2.md) 中 Shim、task 生命周期与运行时选择，预算 3h。软件版本和发行版安装服务方式不同，实际命令按所选版本文档，不把网页 main 的配置直接套给旧版本。

实验 4h：拉取固定镜像，创建/启动/退出一个 task；对照 ctr 的 containers 与 tasks 相关 help，说明元数据对象与运行进程的区别。结合 ps、/proc、日志记录 containerd、Shim、客户进程；对比 runc 启动前后的短暂进程。画 Docker 与 kubelet 两条路径，Kubernetes 入口本周只理解 CRI 分层，不提前部署完整集群。

源码定位 4h：在固定 commit 检索 shim/task 入口，从创建请求到 Shim 管理只读一条路径，用函数名和文件路径注释自己的图。文件位置以本地版本为准，使用 rg 查符号，不按旧博客的行号逐页读。

OverlayFS：linux提供的功能，mount一个类型为overlay的mount点，输入upper和lower、workdir参数，并给定merged点；在内核态动态内存新建一个overlayfs对象，在merged目录上构建一个overlayfs视图，可以看到lower和upper内容，前者只读后者可读写，设计前者的修改会在upper内生成新文件，workdir用于原子化copy-up和用于overlayfs临时工作目录

docker如何启动一个container：从docker run -it ubuntu:22.64 bash开始
先根据镜像名获取image-manifest，从中读取config和layers的编码并下载，然后考虑已有snapshot地构建snapshot避免重复；构建容器的active-snapshot和容器的元数据；用image-manifest中的config和容器元数据等 生成OCI runtime spec；启动container进程并mount overlayfs，最后用runc配合bundle启动实例

container负责下载管理存储镜像，准备snapshot和OCI-config-spec、查询大量容器状态避免手动runc，监督容器进程和持有terminal-container的PTY-Master，回收退出的进程，允许切换不同的container-runtime；containerd shim是由containerd守护进程派发的管理 具体容器runtime的适配层，在容器运行过程中持续生存

> 关于terminal=true时pty的传递：shim构建一个绑定在指定文件地址的socket并runc-create时传入这个地址，runc-create打开为fd并clone传递给runc-init；用这个socket传递pty-master内核地址给shim来让shim把pty-master绑定到fd上

启动过程上：containerd准备包括可写层的rootfs-snapshot，OCI config-spec构成没有mount的bundle，启动shim并通过api调用shim来创建启动停止Task; shim收到启动命令则mount overlayfs，fork+exec形成新进程执行runc create，runc-create进程clone/fork得到容器init进程[runc create 进程fork出init进程运行runc init，与runc create配合进行容器初始化：runc init创建user-namespace、其他ns、mount rootfs和pivot、设置权限并阻塞等待exec(容器初始进程)，runc create进行uid/gid map和cgroup相关配置，保存容器状态state.json];containerd提出start后shim fork子进程runc start解除init进程阻塞运行重启指定的程序

containerd exec吧进程加入现有contianer，与上述过程区别是上述过程是创建ns、cgroup等资源，exec是把当前进程加入指定组

> containerd让shim提供一个通信端点并通过RPC与containerd监听控制命令【这里可以设计为单个进程同时监听和控制容器，也可以单进程负责监听并调用独立进程控制容器，后者可以换用不同的运行时引擎】；containerd可以管理多个shim，一个shim也可以管理多个runc；shim负责运行runc相关指令

containerd的namespace用于解决多应用使用containerd时重名容器的问题：k8s，docker和ctr可能同时调用containerd，为不同应用提供相对隔离的namespace，可以共享底层blob数据，但container元数据、snapshot和task等不互通【content-store可以互通】

ctr pull后查看content可以看到若干Blob，看image也有,snapshot则是一个committed的资源快照；ctr container create[指定runtime、image和启动后运行程序]后查看ctr containers ls和containers info看到spec文件，snapshot增加一个active的容器snapshot，但tasks仍然空；delete container的同时，默认也删除snapshot

docker-cli构造命令向dockerd发送REST-API请求，通过unix-demain-socket在文件系统上构建一个端点接受api调用；dockerd管理volume、容器、api和网络端口映射，通过gRPC API与containerd的socket通信；相比containerd，dockerd有构建image的能力，管理网络和volume[docker创建和管理的持久化数据存储，避免自己mount]并做安全性检查

kubernetes容器编排系统，协调多个节点上容器工作负载；kubectl是cli界面，向kube-apiserver[包括etcd数据库、kube-scheduler和kube-controller-manager]发请求，以上是control-plane；control-plane再根据sche结果向Node上的kubelet发通知，kubelet通过CRI向container发调用；Pod是多个可以共享部分ns和volume的容器，常常先建立一个独立的Pause-Container再把业务容器加入这个container对应的ns和volume共享

## N1：网络带做（6h）

使用 [How Container Networking Works: Building a Bridge Network From Scratch](https://labs.iximiuz.com/tutorials/container-networking-from-scratch)。依次做 netns、veth、bridge、路由，预算 4h；再用 2h 理解 forwarding/NAT/port publishing，时间不足时后半部分只读并记录待实验。

独立验证：两个 Namespace 间连通；关闭某个自建 veth 的 link 后预测并观察失败；恢复后解释所走接口与路由。对照 ip addr、ip route、bridge 和 ss 输出，结束后清理本次创建的对象。只在专用实验 VM 操作教程中的转发和防火墙设置。

## T1：排障课与本周收尾（15h）

- [Missing Semester Debugging and Profiling](https://missing.csail.mit.edu/2020/debugging-profiling/)：2h，选择日志、系统资源与网络连接定位部分；做端口占用定位练习，不做全部 Python 作业。
- 调用链图、网络拓扑和日志整理：3h。
- 浏览目标项目已有测试与 Issue，筛 3 个贡献候选：4h。
- 申请 3h；缓冲 3h。

本周验收：能用自己的进程和日志说明“谁创建客户进程、谁持续管理、退出后谁负责什么”；能解释同网段 veth/bridge 连通与访问外网所需条件的差别。深入 CNI、kube-proxy、Service 网络放到后续具体问题中。
