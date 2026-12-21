# W6：Go 实验驱动器 + 失败恢复 + 预热测量与 Agent 工具循环（12/07–12/13）

日期沿用原计划，实际学习日期可自行填写。前提是 W5 已完成 SDK 真实任务与结果校验；每周按 35h 安排。

## D1：Go 生命周期与记录驱动器（10h）

复习 [Context](https://go.dev/blog/context)、[Add a test](https://go.dev/doc/tutorial/add-a-test)、[Race Detector](https://go.dev/doc/articles/race_detector)，并阅读固定版本 Agent Sandbox 的 SDK/示例，预算 2h。使用所选版本实际提供的接口，不凭记忆编写 API。

实现预算 6h：驱动器完成创建/领取、等待就绪、执行固定任务、记录输出与状态、清理。关联 Claim/Sandbox/Pod 的 ID/UID；用 context 限制请求期限，保留失败样本和错误分类。应用分析脚本继续复用 W5，不重写整套数据分析逻辑。

测试预算 2h：覆盖正常流程、等待超时、执行失败与清理；说明客户端取消能传播到哪一层。CSV/JSON 记录 run_id、实验组、对象 ID、各阶段耗时、成功状态与错误类型。

## E1：真实失败与清理实验（7h）

参考 W5 使用的 [SDK Quickstart](https://github.com/kubernetes-sigs/agent-sandbox/tree/main/examples/python-sdk-quickstart)，结合实际接口做五个实验。每次保留触发步骤、客户端结果、远端状态与最终清理证据。

1. 命令超时（2h）：运行有界 sleep，设置更短的请求/命令超时；客户端返回后检查远端任务是否还活着，区分停止等待与终止执行。
2. 非零退出（1h）：脚本主动报错，保存 stderr 与退出状态，修正后在同会话重跑。
3. 结果传输失败（1h）：执行成功后请求错误的文件路径，判断是否只重试下载，避免重复产生执行副作用。
4. 客户端异常中断（1.5h）：中断本次实验客户端，观察沙箱是否仍在；检查显式删除或实际配置的 TTL 行为，不假定上下文管理器覆盖所有异常退出。
5. 删除与回收（1.5h）：记录删除请求返回到关联资源实际消失的差别；查事件、OwnerReference/finalizer 与 Controller 日志。

## B1：新建与 WarmPool 领取基线（5h）

用 [官方 Quickstart](https://github.com/kubernetes-sigs/agent-sandbox/blob/main/examples/quickstart/README.md) 中 WarmPool/Claim 示例，配合自己的驱动器测量。先准备与验证条件 1h，再采样 2h、整理分析 2h；机器性能或拉取镜像导致超时则使用缓冲。

分三组：镜像未缓存新建、已缓存新建、预热池库存充足时领取。固定节点、镜像 digest、配额、运行时与任务；池耗尽另记一组，不混入库存充足数据。先串行，每组至少 30 次用于探索，资源允许再测并发 5。

定义 T0 请求前、T1 创建 API 返回、T2 客户端观察 Ready、T3 首条固定命令成功、T4 发删除、T5 确认资源消失。用同一客户端单调时钟计算间隔；记录轮询频率。结果文件下载完成另记，不与 T3 混淆。

报告样本数、成功率、超时/错误分类及成功样本的 p50/p95，并注明统计口径；不把小样本 p99 当稳定结论。测量关闭 debug/strace，同时记录空闲池资源成本与内存指标来源。

## A3：最小 Agent 工具循环（4h）

读 [官方 Sandboxed Tools Example（Go）](https://github.com/kubernetes-sigs/agent-sandbox/tree/main/examples/sandboxed-tools)，预算 1h，理解循环在沙箱外、工具执行在沙箱内、多次调用复用工作区的模式。

实践预算 2h：任务为“检查订单数据，生成/修改分析脚本，执行并解释异常行”，最多五次工具调用。记录工具输入、输出、Sandbox ID、耗时与最终结果。已有模型账户时连接模型，凭证保留在外部客户端；没有时用固定调用序列验证并标注“脚本化工作流”。

总结预算 1h：说明复用环境保留了什么状态、失败后如何恢复、最终如何清理。不扩展多 Agent、前端或完整平台。
