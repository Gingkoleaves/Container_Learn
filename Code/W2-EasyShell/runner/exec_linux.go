//go:build linux

package runner

import (
	"bytes"
	"context"
	"errors"
	"fmt"
	"os"
	"os/exec"
	"syscall"
	"time"
)

const defaultWaitDelay = 500 * time.Millisecond

func runCommand(ctx context.Context, task Task) Result {
	start := time.Now()
	res := Result{TaskID: task.ID, ExitCode: -1}

	if ctxErr := ctx.Err(); ctxErr != nil {
		res.Duration = time.Since(start)
		res.Err = ctxErr
		return res
	}

	cmd := exec.CommandContext(ctx, task.Name, task.Args...)

	cmd.SysProcAttr = &syscall.SysProcAttr{Setpgid: true}

	cmd.Cancel = func() error {
		if cmd.Process == nil {
			return nil
		}
		err := syscall.Kill(-cmd.Process.Pid, syscall.SIGKILL)
		if errors.Is(err, syscall.ESRCH) {
			return os.ErrProcessDone
		}
		return err
	}

	cmd.WaitDelay = defaultWaitDelay

	var stdout bytes.Buffer
	cmd.Stdout = &stdout
	err := cmd.Run()

	if cmd.Process != nil {
		_ = syscall.Kill(-cmd.Process.Pid, syscall.SIGKILL)
	}

	res.Stdout = stdout.String()
	res.Duration = time.Since(start)

	if err == nil {
		res.ExitCode = 0
		return res
	}

	if ctxErr := ctx.Err(); ctxErr != nil {
		res.ExitCode = -1
		res.Err = fmt.Errorf("command stopped: %w", ctxErr)
		return res
	}

	var exitErr *exec.ExitError
	if errors.As(err, &exitErr) {
		res.ExitCode = exitErr.ExitCode()
		res.Err = err
		return res
	}

	res.ExitCode = -1
	res.Err = err
	return res
}
