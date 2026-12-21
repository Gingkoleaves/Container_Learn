//go:build linux

package runner

import (
	"context"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"syscall"
	"testing"
	"time"
)

func TestPool_NormalExitAndConcurrency(t *testing.T) {
	pool := NewPool(4)

	// 8 个各耗时 100ms 的任务，4-worker 并发理想耗时约 200ms（串行要 800ms）
	tasks := make([]Task, 8)
	for i := range tasks {
		tasks[i] = Task{
			ID:      fmt.Sprintf("ok-%d", i),
			Name:    "sh",
			Args:    []string{"-c", fmt.Sprintf("sleep 0.1; printf 'task-%d'", i)},
			Timeout: 2 * time.Second,
		}
	}

	start := time.Now()
	results := pool.Run(context.Background(), tasks)
	elapsed := time.Since(start)

	if len(results) != len(tasks) {
		t.Fatalf("got %d results, want %d", len(results), len(tasks))
	}

	for i, res := range results {
		wantOut := fmt.Sprintf("task-%d", i)
		if res.Err != nil {
			t.Errorf("task %s unexpected err: %v", res.TaskID, res.Err)
		}
		if res.ExitCode != 0 {
			t.Errorf("task %s got exit code %d, want 0", res.TaskID, res.ExitCode)
		}
		if res.Stdout != wantOut {
			t.Errorf("task %s got stdout %q, want %q", res.TaskID, res.Stdout, wantOut)
		}
	}

	// 留出宽松余量避免高负载误报，但仍能明显区分 4 并发与串行
	if elapsed >= 700*time.Millisecond {
		t.Errorf("8 tasks took %v; expected 4-worker parallel speedup", elapsed)
	}
}

func TestPool_NonZeroExit(t *testing.T) {
	pool := NewPool(4)
	tasks := []Task{
		{
			ID:      "fail-42",
			Name:    "sh",
			Args:    []string{"-c", "printf 'boom'; exit 42"},
			Timeout: 2 * time.Second,
		},
	}

	results := pool.Run(context.Background(), tasks)
	res := results[0]

	if res.Err == nil {
		t.Fatal("expected non-nil error for non-zero exit")
	}
	if res.ExitCode != 42 {
		t.Errorf("got exit code %d, want 42", res.ExitCode)
	}
	if res.Stdout != "boom" {
		t.Errorf("got stdout %q, want %q", res.Stdout, "boom")
	}
}

func TestPool_TaskTimeout(t *testing.T) {
	pool := NewPool(4)
	tasks := []Task{
		{
			ID:      "slow-task",
			Name:    "sh",
			Args:    []string{"-c", "sleep 10"},
			Timeout: 150 * time.Millisecond,
		},
	}

	start := time.Now()
	results := pool.Run(context.Background(), tasks)
	elapsed := time.Since(start)
	res := results[0]

	if !errors.Is(res.Err, context.DeadlineExceeded) {
		t.Fatalf("got err %v, want context.DeadlineExceeded", res.Err)
	}
	if res.ExitCode != -1 {
		t.Errorf("got exit code %d, want -1", res.ExitCode)
	}
	if elapsed > 2*time.Second {
		t.Errorf("timeout took too long: %v", elapsed)
	}
}

func TestPool_ContextCancel(t *testing.T) {
	pool := NewPool(4)
	ctx, cancel := context.WithCancel(context.Background())

	// 6 个慢任务：4 个进入运行，2 个在队列等待
	tasks := make([]Task, 6)
	for i := range tasks {
		tasks[i] = Task{
			ID:   fmt.Sprintf("cancel-%d", i),
			Name: "sh",
			Args: []string{"-c", "sleep 10"},
		}
	}

	go func() {
		time.Sleep(150 * time.Millisecond)
		cancel()
	}()

	start := time.Now()
	results := pool.Run(ctx, tasks)
	elapsed := time.Since(start)

	if elapsed > 2*time.Second {
		t.Errorf("cancel took too long: %v", elapsed)
	}
	for _, res := range results {
		if !errors.Is(res.Err, context.Canceled) {
			t.Errorf("task %s got err %v, want context.Canceled", res.TaskID, res.Err)
		}
		if res.ExitCode != -1 {
			t.Errorf("task %s got exit code %d, want -1", res.TaskID, res.ExitCode)
		}
	}
}

func TestPool_ProcessTreeCleanup(t *testing.T) {
	pool := NewPool(4)
	pidFile := filepath.Join(t.TempDir(), "grandchild.pid")

	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()

	// sh 启动孙进程 sleep 30，将其 PID 写入 pidFile，然后 wait 阻塞
	tasks := []Task{
		{
			ID:   "tree-cleanup",
			Name: "sh",
			Args: []string{"-c", `sleep 30 & echo $! > "$1"; wait`, "_", pidFile},
		},
	}

	done := make(chan []Result, 1)
	go func() {
		done <- pool.Run(ctx, tasks)
	}()

	// 1. 等待孙进程真正启动并写出 PID（消除硬编码 sleep 导致的测试不稳定）
	childPID := waitForPIDFile(t, pidFile, 2*time.Second)

	// 2. 确认孙进程此时确实存活（signal 0 只做存在性检查，不杀进程）
	if err := syscall.Kill(childPID, 0); err != nil {
		t.Fatalf("expected grandchild pid %d to be alive before cancel, got: %v", childPID, err)
	}

	// 3. 触发取消，验证整棵进程树被清理且 Run 迅速返回
	cancelStart := time.Now()
	cancel()

	var results []Result
	select {
	case results = <-done:
	case <-time.After(2 * time.Second):
		t.Fatal("pool.Run hung after cancel; stdout pipe may still be held by orphan process")
	}

	if !errors.Is(results[0].Err, context.Canceled) {
		t.Errorf("got err %v, want context.Canceled", results[0].Err)
	}
	t.Logf("pool.Run returned in %v after cancel", time.Since(cancelStart))

	// 4. 轮询确认孙进程已被杀掉并回收（返回 ESRCH）
	deadline := time.Now().Add(1 * time.Second)
	for {
		err := syscall.Kill(childPID, 0)
		if errors.Is(err, syscall.ESRCH) {
			break // 成功：孙进程已不存在
		}
		if time.Now().After(deadline) {
			// 防止测试失败时残留测试进程，顺手清理一下
			_ = syscall.Kill(childPID, syscall.SIGKILL)
			t.Fatalf("grandchild pid %d is still alive after cancel (kill 0 err=%v)", childPID, err)
		}
		time.Sleep(20 * time.Millisecond)
	}
}

func waitForPIDFile(t *testing.T, path string, timeout time.Duration) int {
	t.Helper()
	deadline := time.Now().Add(timeout)
	for time.Now().Before(deadline) {
		data, err := os.ReadFile(path)
		if err == nil {
			s := strings.TrimSpace(string(data))
			if pid, convErr := strconv.Atoi(s); convErr == nil && pid > 0 {
				return pid
			}
		}
		time.Sleep(10 * time.Millisecond)
	}
	t.Fatalf("timed out waiting for pid file %s", path)
	return 0
}
