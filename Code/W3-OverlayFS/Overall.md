                  Docker CLI
                      │
                      │ Docker REST API
                      ▼
                   dockerd
                      │
                      │ gRPC / containerd client
                      ▼
                 containerd
                /          \
               /            \
       镜像与存储管理        运行时管理
             │                  │
       ┌─────┴─────┐            ▼
       │           │      containerd-shim
 Content Store  Snapshotter     │
       │           │            ▼
       │      Diff Applier     runc
       │           │            │
───────┴───────────┴────────────┴──────
                 Linux Kernel