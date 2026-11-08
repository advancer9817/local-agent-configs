package main

import (
	"context"
	"crypto/sha256"
	"errors"
	"fmt"
	"io"
	"os"
	"path/filepath"
)

type contextReader struct {
	ctx context.Context
	r   io.Reader
}

func (r contextReader) Read(p []byte) (int, error) {
	if err := r.ctx.Err(); err != nil {
		return 0, err
	}
	return r.r.Read(p)
}

// Copy the database AND committed WAL frames to private local storage. Never
// copy shared memory or open the original database in writable/immutable mode.
// A second complete read verifies that both files remained unchanged while
// copying; a changing source is retried instead of silently losing WAL history.
func snapshotHermesDB(ctx context.Context, path string) (string, func(), error) {
	dir, err := os.MkdirTemp("", "hindsight-hermes-*")
	if err != nil {
		return "", nil, err
	}
	cleanup := func() { _ = os.RemoveAll(dir) }
	local := filepath.Join(dir, "state.db")
	for attempt := 0; attempt < 3; attempt++ {
		digests := map[string]string{}
		stable := true
		for _, suffix := range []string{"", "-wal"} {
			digest, err := copyHermesFile(ctx, path+suffix, local+suffix)
			if suffix == "-wal" && errors.Is(err, os.ErrNotExist) {
				_ = os.Remove(local + suffix)
				digests[suffix] = "missing"
				continue
			}
			if err != nil {
				cleanup()
				return "", nil, err
			}
			digests[suffix] = digest
		}
		for _, suffix := range []string{"", "-wal"} {
			digest, err := copyHermesFile(ctx, path+suffix, "")
			if suffix == "-wal" && errors.Is(err, os.ErrNotExist) {
				digest, err = "missing", nil
			}
			if err != nil {
				cleanup()
				return "", nil, err
			}
			if digest != digests[suffix] {
				stable = false
			}
		}
		if stable {
			return local, cleanup, nil
		}
	}
	cleanup()
	return "", nil, errors.New("Hermes 数据库正在变化，请稍后重试")
}

func copyHermesFile(ctx context.Context, source, destination string) (string, error) {
	info, err := os.Lstat(source)
	if err != nil {
		return "", err
	}
	if !info.Mode().IsRegular() {
		return "", errors.New("数据库或 WAL 不是普通文件")
	}
	f, err := os.Open(source)
	if err != nil {
		return "", err
	}
	defer f.Close()
	h := sha256.New()
	var writer io.Writer = h
	if destination != "" {
		out, err := os.OpenFile(destination, os.O_CREATE|os.O_TRUNC|os.O_WRONLY, 0600)
		if err != nil {
			return "", err
		}
		_, copyErr := io.Copy(io.MultiWriter(out, h), contextReader{ctx, f})
		closeErr := out.Close()
		if copyErr != nil {
			return "", copyErr
		}
		if closeErr != nil {
			return "", closeErr
		}
	} else if _, err := io.Copy(writer, contextReader{ctx, f}); err != nil {
		return "", err
	}
	return fmt.Sprintf("%x", h.Sum(nil)), nil
}
