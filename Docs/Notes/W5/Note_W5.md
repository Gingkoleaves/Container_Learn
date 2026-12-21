# W5：Kubernetes 基础 + Agent Sandbox 真实使用与源码（11/30–12/06）

日期沿用原计划，实际学习日期可自行填写。每周按 35h 安排；下面是待完成的学习与实验，不是已完成记录。

## K1：Kubernetes 对象与 Controller（8h）

按顺序读与做：

1. 读 [Kubernetes Basics](https://kubernetes.io/docs/tutorials/kubernetes-basics/) 的 Deploy、Explore、Expose，预算 3h。能用 kubectl 查看 Pod、Deployment、Service、日志和事件；重点理解期望状态与实际状态，不做完整运维课程。
2. 读 [Custom Resources](https://kubernetes.io/docs/concepts/extend-kubernetes/api-extension/custom-resources/) 与 [Kubebuilder Book](https://book.kubebuilder.io/introduction) 中 API、Reconciliation 相关内容，预算 3h。解释 CRD、spec/status、Reconcile、OwnerReference、finalizer；跟随一个示例找到 Reconcile 入口，不另造完整业务 Operator。
3. 读 [RuntimeClass](https://kubernetes.io/docs/concepts/containers/runtime-class/)，预算 2h。把 W4 的 runsc 与 Kubernetes 节点 runtime handler 联系起来：runtimeClassName 引用哪个 handler，节点上谁负责执行它？保存配置与实际运行证据。

## A1：Agent Sandbox 部署与真实任务（10h）

先用 [官方 Quickstart](https://github.com/kubernetes-sigs/agent-sandbox/blob/main/examples/quickstart/README.md) 和 [Python SDK Quickstart](https://github.com/kubernetes-sigs/agent-sandbox/tree/main/examples/python-sdk-quickstart)，完成集群、Controller/扩展资源、Router 与 SDK 配置，预算 5h。记录仓库 release/commit、SDK 版本与镜像 digest，样例和部署配置保持版本一致。基础集群跑通后再验证 gVisor；尚未启用时如实标记。

真实任务预算 3h：迁移此前 OpenSandbox 的订单分析任务；如果此前未做，先准备几十行 orders.csv 和标准库分析脚本。数据包含重复订单、空金额、非法金额，执行前明确处理规则与预期答案。

依次做：创建 → 上传 CSV/脚本 → 执行 → 下载 summary.json/rejected_rows.json → 核对答案 → 同会话修改重跑 → 新会话检查文件隔离 → 删除并检查实际资源消失。SDK 调用成功不替代结果正确性检查。

余下 2h 保存 Pod/Claim/Sandbox 状态、运行时日志和请求路径。区分 SDK/Router 请求失败、Pod 未就绪与命令非零退出；首次应用驱动可用 Python，W6 再用 Go 实现生命周期记录。

## A2：生命周期源码与贡献选题（8h）

从 [Agent Sandbox 仓库](https://github.com/kubernetes-sigs/agent-sandbox) 的 API、Controller 和现有测试出发，在固定 commit 中跟踪 Claim → 领取/新建 Sandbox → Pod Ready → 删除/回收的一条路径，预算 5h。用 rg 找资源类型、Reconcile 入口和状态更新函数，记录文件、函数和调用关系，不按旧文章的行号阅读。

重点回答：Claim 如何关联 Sandbox？WarmPool 如何分配和补充库存？重复 Reconcile 如何处理？Ready 由谁设置？删除 Claim 后底层资源是否立即消失？以代码和实验为准。

选题预算 3h：读仓库贡献/开发/测试指南，查现有 Issue 和测试，筛三个候选，选一个与实际使用问题相关、约 20–40h 能完成的测试/修复。先排除配置与重复问题，不为提交 PR 人为制造 Bug。
