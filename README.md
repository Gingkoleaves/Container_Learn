# Container_Learn

Linux 容器底层机制、OCI / `runc`、`containerd`、gVisor、Kubernetes 与 Agent Sandbox 的系统学习笔记与 Go 工程实践仓库。

## 目录结构

```text
Container_Learn/
├── Code/
│   └── W1-GoBase/                     # Go 起步与模块基础（go.mod, hello.go）
├── Docs/
│   ├── Notes/
│   │   ├── W1/                        # W1 笔记与实验截图
│   │   ├── W2/                        # W2 笔记
│   │   ├── W3/                        # W3 笔记
│   │   ├── W4/                        # W4 笔记
│   │   ├── W5/                        # W5 笔记
│   │   ├── W6/                        # W6 笔记
│   │   └── assets/                    # cgroup v2、Capabilities/Seccomp 专题资料
│   └── assets/
│       ├── Sandbox学习路线_*.md       # 阶段学习路线、执行看板与审查指南
│       └── oci-linux-translation/     # OCI runtime-spec config-linux.md 中文翻译与构建脚本
├── LICENSE                            # MITNC-1.0 许可证
└── .gitignore
```

## 学习路线（W1–W6）

| 阶段 | 主题 | 笔记 |
| :--- | :--- | :--- |
| **W1** | Linux 容器机制（Namespace / cgroup v2 / Capabilities / Seccomp）+ Go 起步 | [Note_W1.md](Docs/Notes/W1/Note_W1.md) |
| **W2** | Go 并发工程（短命令执行器与进程树清理）+ OCI / `runc` | [Note_W2.md](Docs/Notes/W2/Note_W2.md) |
| **W3** | `containerd` / CRI / Shim + 单机容器网络 | [Note_W3.md](Docs/Notes/W3/Note_W3.md) |
| **W4** | gVisor 架构、运行与源码路径 | [Note_W4.md](Docs/Notes/W4/Note_W4.md) |
| **W5** | Kubernetes 基础 + Agent Sandbox 实践与源码 | [Note_W5.md](Docs/Notes/W5/Note_W5.md) |
| **W6** | Go 实验驱动器 + 失败恢复 + 预热测量与 Agent 工具循环 | [Note_W6.md](Docs/Notes/W6/Note_W6.md) |

### 专题与参考资料

- 学习路线规划：[基础阶段课程与实验](Docs/assets/Sandbox学习路线_基础阶段课程与实验.md) · [执行看板](Docs/assets/Sandbox学习路线_执行看板.md) · [审查与执行指南](Docs/assets/Sandbox学习路线_审查与执行指南.md) · [真实使用实践](Docs/assets/Sandbox学习路线_真实使用实践.md)
- 专题文档：[cgroup v2 学习文档](Docs/Notes/assets/cgroup-v2学习文档.md) · [L5 Capabilities & Seccomp](Docs/Notes/assets/L5_Capabilities_Seccomp.html)
- OCI 规范翻译：[OCI Linux 容器配置中文翻译](Docs/assets/oci-linux-translation/OCI-Linux-容器配置-中文翻译.html)（基于 [config-linux.md](Docs/assets/oci-linux-translation/config-linux.md)）

## 环境说明

- 实验环境：Linux / WSL2，Go `1.27`
- 本地外部课程资料（如 `cs695/`）、Go 安装包、编译产物及临时备份文件已通过 `.gitignore` 排除，不纳入版本控制

## License

本仓库采用 **MIT + NO CLAUDE License (MITNC-1.0)**（SPDX: `LicenseRef-MITNC-1.0`），详见 [LICENSE](LICENSE)。

`Docs/assets/oci-linux-translation/` 目录保留其上游 OCI 规范文档的原始许可证，详见 [Docs/assets/oci-linux-translation/LICENSE](Docs/assets/oci-linux-translation/LICENSE)。
