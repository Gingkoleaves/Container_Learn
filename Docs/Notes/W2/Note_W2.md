# W2：Go 并发工程 + OCI/runc（11/09–11/15）

## G2：Go 从语法走到可测试任务执行器（10h）

1. 在 [Tour](https://go.dev/tour/list) 完成 Methods and interfaces 与 [Concurrency](https://go.dev/tour/concurrency/1)，重点 goroutine/channel/select/mutex，预算 4h。选做 Equivalent Binary Trees；Web Crawler 不作为必做。【已经在W1完成】
2. 读 [Go Concurrency Patterns: Context](https://go.dev/blog/context) 的取消/截止时间传播，预算 1h；读 [Pipelines and cancellation](https://go.dev/blog/pipelines) 的发送、接收与提前退出示例，预算 1h。两篇是经典文章，当前 API 签名以标准库为准。
3. 做 [Add a test](https://go.dev/doc/tutorial/add-a-test)，查 [Race Detector](https://go.dev/doc/articles/race_detector)，再查 [os/exec](https://pkg.go.dev/os/exec) 的 CommandContext、Start、Wait、ExitError，预算 1h。
4. 用余下 3h 写 4-worker 的短命令执行器：接收固定任务，记录 stdout/退出码，支持 context 超时。测试正常退出、非零退出、取消；运行 go test 和适用环境下的 go test -race。只处理直接子进程，明确记录暂未实现进程树整体清理。

Context：针对go服务器接收请求并在goroutine上处理，google开发的将request相关信息传递给所有相关goroutine的软件包，核心是接口类型Context

Context有四个方法：Done() <- chan struct{}返回只能接受的channel，任务取消和超时时关闭；Err() error返回任务结束原因；Deadline() (deadline time.Time,ok bool)返回截止时间，如果置了截止时间，ok 为 true；否则为 false；Value(key interface{}) interface{}根据键读取信息，传递

创建ctx时往往同时返回一个cancel函数负责关闭这个context，这样分离数据的查询权限和取消权限；context的cancel不会影响goroutine，goroutine要自己响应cancel结束运行；通过调用goroutine时把ctx作为参数向下传递来通知

context往往从已有的context派生，上层cancel会传递到下层；常常从context.Background()派生[这是一个没有截止时间的空context]，或从req.Context()作起点来继承客户端断开作为cancel；关于取消的方式，ctx,cancel:=context.withcancel(parent-context)调用返回的cancel函数手动取消，withTimeout(parent,timelimit)经过一段时间取消但也允许提前手动取消，withValue(parent,key,value)在返回的context上附加key-value

使用方法上，在主函数中创建context【并在最后defer cancel()，谁创建ctx谁取消】，作为参数传递到子任务，子任务通过ctx.Done()阻塞读ctx结束与否，Err()不阻塞地读ctx结束与否,或ctx.Value(key)获取键值对信息；注意在接受ctx的子任务中要考虑，ctx被cancel不等于goroutine子任务退出

Pipeline：用多个chan串联形成的处理链条，形式上是多个参数为chan并返回chan的函数，func1(func2(func3())),记得每个函数内部要defer close(ch)关闭通道不然range迭代器一直尝试取出，导致后续函数也卡死【一种解决方法是引入ctx控制，在上游chan迟迟没有信号时main直接cancel context，函数内部select case <-chan 和case ctx.Done()检测到canceled ctx直接退出】

fanout用一个chan作为多个相同的下游函数调用的参数，这几个相同的任务都可以从chan中读取；fanin为多个上游任务各分配一个转发者，读取后写入相同的ch，同时使用WaitGroup add和done在每个转发者内done，保证所有转发者完成后再进行返回值chan的close【这个转发器函数需要接受多个通道，参数写为inputs ... <-chan int，表示可变参数数量，函数内inputs是一个通道的切片，但是调用时是一个个传进去[也可以外部通道切片展开channels...]】;另外，为了保证上游chan出现问题是main仍然能够关闭下游chan，在main中make一个done chan，在任务完成后close：在merge()内为每个任务分发时函数内部select case<-done return，这个done-chan永远不主动发，只有结束后<-done才返回0值[这是为了避免在子任务中持续等待上游可能总结束不了的任务]

> 切片 = 起始位置 + 长度 len + 容量 cap

back-pressure指由于消费者处理慢导致层层chan堵塞导致生产者发送堵塞；goroutine在return前要发送结果和错误到通道[如果go func(){}()的返回值不够的话，可以通过通道传输数据]

为代码增加单元测试：在package目录内运行go test会收集所有以\_test.go结尾的文件并运行，\_test.go也归属于一个package，以TestXxx命名的函数被认为是测试函数，Xxx不需要与被测函数名一一对应，在内对编写调用完成测试逻辑

Race-Detector：在go命令后加上-race 来使用内置race-detector；检测到竞争则返回一个报告.log描述goroutine竞争情况;go test -race只在运行时检测内存访问，不会检查出未运行和正好没竞争的情况；文件可以加上//go:build !race在运行go test -race时排除本文件，这是因为-race引入耗时可能影响测试

常见竞争问题：循环变量通过闭包传入goroutine而不是通过参数，goroutine不保证启动后立刻运行，所以循环变量可能更新，而通过参数则会立刻计算参数值后启动goroutine，保证外层循环变量不影响goroutine；闭包内错误更新外部指针对象，而不是创建新值；map查询和写入同时进行，用Mutex保护；int类型用原子操作；chan在gorouitne中发送而外部关闭，需要在外部<-c等待或者wg.Wait()再close()

os.exec库可以执行命令，并在Cmd:=exec.Command(...)后Cmd.Output执行并获取结果，Cmd.Run()等待结束返回错误，.Start()只启动；这是启动操作系统进程，而不是goroutine在当前进程内运行

进程组将多个进程打包为job，用于批量发信号和确定终端归属[一个终端只能有一个前台进程组]；文件名后缀\_linux.go只在linux下编译，首行//go:build linux效果一样；CommandContext本质是启动一个goroutine监听ctx超时并调用cancel函数

## R1：OCI 阅读与 runc 带做（12h）

按顺序读与做：

- [runc README](https://github.com/opencontainers/runc) 的 Creating an OCI bundle、Running containers 等使用部分，先走通官方示例，预算 4h。rootfs 使用 README 提供的方法准备，镜像/架构匹配；不要只生成 config.json 就认为 bundle 完整。
- [OCI runtime.md](https://github.com/opencontainers/runtime-spec/blob/main/runtime.md) 的状态与生命周期，再查 [config-linux.md](https://github.com/opencontainers/runtime-spec/blob/main/config-linux.md) 中 namespaces、resources、seccomp 的相关字段，预算 3h。目标是找到具体字段，不背完整规范。
- 本地实验预算 5h：独立执行 create → state → start → state → kill → delete；在每步保存状态与进程树。将 resources、capabilities 或 seccomp 中一项配置改变，预测结果，再用最小程序验证。seccomp 可选一个目标程序明确使用且非启动必需的调用，返回 EPERM，并保留规则与调用错误的证据。

runc：一个满足oci-runtime的cli-tool，基于go；是low-level的工具而不是面向用户的软件；runc运行需要已有的OCI格式bundle

OCI-runtime：容器运行时需要有以下几个state字段[ociVersion、主机unique的id，status，容器进程的pid、bundle容器的fs和可选的annotaion]，status上creating配置准备环境-created准备环境配置好但没有开始执行进程-running开始在容器中执行-stopped终止；在各个state内可以安插hooks即预先写定的程序；runtime必须支持stat查看状态、create按照config配置环境、start启动一个容器开始运行进程，kill关闭容器，delete删除容器创建时产生的资源

给定一个OCI配置文件和对应fs目录，runtime创建并启动一个容器并管理生命周期；下面介绍linux容器的配置要求；另外，linux程序abi常常假设fs提供了/proc,/sys,/dev/pts,/dev/shm的目录，所以容器的fs也应当提供这些子目录

8个命名空间在配置文件中必须提到，可以用path指定使用的命名空间，否则默认新建对应namespace，如果config中没有列出某种namespace则会继承运行时进程的命名空间；config中可以提到宿主与容器间uid和gid的映射，可以提到时钟的偏移，可以列出容器中必须提供的设备且只能访问这些设备[配置文件只负责给出要求，实现归runc];指定容器中必须可用的网络设备，runtime则按名称识别并从宿主机网络命名空间移入容器网络命名空间，且在设备属于容器时无法把网络设备从命名空间中移出；还有cpu、mem、io等资源上容器整体的使用权重；seccomp对各系统调用的处理

cgroupPath指定容器的运行进程在哪个cgroup中，namespace.cgroup指定cgroup-namespace的root；cgroupPath的绝对目录从host的cgroup挂载点开始，相对路径从runc选定的起始点开始；runc可以选择将容器中cgroup fs交给容器进程对应的用户管理[即容器管理进程可以管理他的cgroup下的子目录，将cgroup目录的操作权限从宿主机root提供给容器内进程，通过修改文件持有者uid的方式]；默认上希望同时新建cgroup-ns和保证挂载当前进程的cgroup-ns后才考虑上述放宽权限操作

一个bundle包括一个文件系统和一个spec-config；runc create创建容器进程然后阻塞，start只是解除阻塞，所以create不能使用terminal=True，因为这样pty的master被丢弃了后续start后无法获取【要么通过另一个进程暂时存储pty，要么关闭terminal】；host上普通用户不能创建容器，这通过rootless选项创建uid-namespace获得capacity权限实现，这存在安全隐患所以部分系统不允许普通用户unshare(uid-ns)

## F1：rootfs 补全（5h）

回到 [文件系统教程](https://labs.iximiuz.com/tutorials/container-filesystem-from-scratch) 的 pivot_root、/proc、完整创建示例；理解 /dev、/sys 的职责即可，先不做全部 bonus。手工路径与 runc 路径各跑一次，指出 runc 代替你完成了哪些步骤。

namespace创建、mount、pivot-root、环境配置hostname等、创建cgroup控制资源、配置seccomp和只读以及屏蔽路径
