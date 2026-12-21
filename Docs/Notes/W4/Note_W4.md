# 五、W4：gVisor 架构、运行与一条源码路径（11/23–11/29）

## V1：官方文档就是本周主教材（10h）

依次使用：

1. [Docker Quickstart](https://gvisor.dev/docs/user_guide/quick_start/docker/)：安装、注册 runtime、显式选择 runsc 并验证，4h 含实验。安装命令按架构与当前文档执行。
2. [Introduction to gVisor security](https://gvisor.dev/docs/architecture_guide/intro/)：理解 Sentry、隔离边界与组件职责，2h，画图而非背安全结论。
3. [Platform Guide](https://gvisor.dev/docs/architecture_guide/platforms/)：区分 systrap/KVM，1h。VM 环境优先验证 systrap，不为本周实验强求嵌套 KVM。
4. [Debugging](https://gvisor.dev/docs/user_guide/debugging/)：开启客户系统调用日志，排查一次启动或调用问题，3h；基准测试前关闭 debug/strace。

## V2：固定一条系统调用路径（10h）

选择 getpid 或 getppid，先运行小程序、收集 runsc 客户日志。再从 [gVisor 的 Linux 系统调用实现目录](https://github.com/google/gvisor/tree/master/pkg/sentry/syscalls/linux) 出发，在自己的固定 commit 中检索 Getpid/Getppid 与 syscall table。文件会变动，下面是本地检索示例，不是假定某个固定文件存在：

```bash
rg -n 'func (Getpid|Getppid)|Getpid|Getppid' pkg/sentry
rg -n 'getpid|getppid' pkg/sentry/syscalls
```

时间分配：定位入口与表 3h，解释返回值来自哪个 task/PID 视图 3h，关联日志与源码写说明 2h，复查或尝试构建 2h。基础阶段不要求读完 systrap 切换、内存管理或 Netstack。以“能够指出调度入口、实现和返回值来源”为准，不把全链单步调试设为强制门槛。

## V3：runc/runsc 对照实验（6h）

同镜像、同输入做三组小负载：打印 PID/父 PID；读写临时文件并核对内容；发起本地 HTTP 请求并核对结果。分别记录成功/错误、客户日志与宿主进程视图。程序简单到可以手工确认行为；不把不同运行时的宿主 PID、客户 PID 直接混为一个对象。

报告写清配置、可观察差异和解释；时间只作探索数据，不在调试日志开启时比较性能。不要为了“演示差异”预先假定某个正常程序必然在 gVisor 失败。

剩余：报告与源码图 3h、申请 3h、缓冲 3h，共 35h。

本周验收：能实际证明选择了 runsc；有一条系统调用的源码说明；能区分客户调用、Sentry 工作与宿主调用。W4 结束时才开始下一阶段的 Kubernetes/Agent Sandbox 主项目。
