package runner

import "time"

type Task struct {
	ID      string
	Name    string
	Args    []string
	Timeout time.Duration
}

type Result struct {
	TaskID   string
	Stdout   string
	ExitCode int
	Duration time.Duration
	Err      error
}
