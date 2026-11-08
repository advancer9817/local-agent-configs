package main

import (
	"context"
	"database/sql"
	"errors"
	"os"
	"path/filepath"
	"testing"
	"time"
)

func TestHermesSnapshotIncludesUncheckpointedWAL(t *testing.T) {
	path := filepath.Join(t.TempDir(), "state.db")
	db, err := sql.Open("sqlite", path)
	if err != nil {
		t.Fatal(err)
	}
	defer db.Close()
	for _, query := range []string{
		"PRAGMA journal_mode=WAL", "PRAGMA wal_autocheckpoint=0",
		"CREATE TABLE sessions(id TEXT,title TEXT,cwd TEXT,started_at REAL,ended_at REAL)",
		"CREATE TABLE messages(id INTEGER,session_id TEXT,role TEXT,content TEXT,timestamp REAL)",
		"INSERT INTO sessions VALUES('wal-only','History','/project',1,2)",
		"INSERT INTO messages VALUES(1,'wal-only','user','Uncheckpointed conversation',1)",
	} {
		if _, err := db.Exec(query); err != nil {
			t.Fatal(err)
		}
	}
	before := map[string]string{}
	for _, suffix := range []string{"", "-wal", "-shm"} {
		before[suffix], err = copyHermesFile(context.Background(), path+suffix, "")
		if err != nil {
			t.Fatal(err)
		}
	}
	local, cleanup, err := snapshotHermesDB(context.Background(), path)
	if err != nil {
		t.Fatal(err)
	}
	defer cleanup()
	if _, err := os.Stat(local + "-shm"); !errors.Is(err, os.ErrNotExist) {
		t.Fatal("source shared memory was copied")
	}
	var sources []Source
	err = scanHermesDBAt(context.Background(), local, path, time.Hour, 1024*1024, func(s Source) error { sources = append(sources, s); return nil })
	if err != nil || len(sources) != 1 || sources[0].SessionID != "wal-only" || sources[0].Text != "user: Uncheckpointed conversation" || sources[0].Path != path {
		t.Fatalf("WAL history lost: %+v %v", sources, err)
	}
	for suffix, want := range before {
		after, err := copyHermesFile(context.Background(), path+suffix, "")
		if err != nil || after != want {
			t.Fatalf("original %s changed: %v", suffix, err)
		}
	}
	storageErr := errors.New("fixture storage failure")
	if err := scanHermesDB(context.Background(), path, time.Hour, 1024*1024, func(Source) error { return storageErr }); !errors.Is(err, storageErr) {
		t.Fatalf("callback failure was swallowed: %v", err)
	}
	cleanup()
	if _, err := os.Stat(local); !errors.Is(err, os.ErrNotExist) {
		t.Fatal("snapshot not cleaned")
	}
}

func TestExtractionContinuesAfterBrokenHermesDatabase(t *testing.T) {
	root, stage := t.TempDir(), t.TempDir()
	bad := filepath.Join(root, "state.db")
	good := filepath.Join(root, "note.md")
	oldFile(t, bad, "not a database")
	oldFile(t, good, "Keep the other source")
	inv := Inventory{Sources: []Source{
		{ID: "a", Agent: "hermes", Path: bad, Status: "discovered"},
		{ID: "z", Agent: "document", Path: good, Status: "discovered"},
	}}
	var last DiscoveryProgress
	result, err := extractDiscovered(context.Background(), defaultConfig(), inv, []string{"a", "z"}, stage, func(string) {}, func(_ Inventory, p DiscoveryProgress) { last = p })
	if err != nil || len(result.Sources) != 2 || result.Ready != 1 || result.Sources[0].Status != "error" || result.Sources[1].Status != "ready" || last.Files != 2 {
		t.Fatalf("one bad source stopped extraction: %+v, progress %+v, %v", result, last, err)
	}
}

func TestHermesSnapshotCancellation(t *testing.T) {
	path := filepath.Join(t.TempDir(), "state.db")
	oldFile(t, path, "fixture")
	ctx, cancel := context.WithCancel(context.Background())
	cancel()
	_, _, err := snapshotHermesDB(ctx, path)
	if !errors.Is(err, context.Canceled) {
		t.Fatalf("cancellation ignored: %v", err)
	}
}

// Opt-in read-only validation of a mounted database. No conversation bodies are
// logged, and no remote API is contacted.
func TestHermesMountedReadOnly(t *testing.T) {
	path := os.Getenv("HERMES_READONLY_FIXTURE")
	if path == "" {
		t.Skip("no mounted fixture requested")
	}
	count := 0
	err := scanHermesDB(context.Background(), path, 24*time.Hour, 10*1024*1024, func(s Source) error { count++; return nil })
	if err != nil {
		t.Fatal(err)
	}
	t.Logf("read %d sessions", count)
}
