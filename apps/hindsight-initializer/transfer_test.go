package main

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"net/http"
	"net/http/httptest"
	"path/filepath"
	"strings"
	"sync"
	"sync/atomic"
	"testing"
	"time"
)

func TestConcurrentPreparationPublishesPartialResultsAndReusesFailedReceipt(t *testing.T) {
	var active, peak, submissions, retries atomic.Int32
	var fail atomic.Bool
	fail.Store(true)
	var mu sync.Mutex
	texts := map[string]string{}
	ready, release := make(chan struct{}), make(chan struct{})
	var readyOnce, releaseOnce sync.Once
	defer releaseOnce.Do(func() { close(release) })
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		switch {
		case r.Method == "POST" && strings.HasSuffix(r.URL.Path, "/archives"):
			var payload struct {
				Batch   string `json:"batch_id"`
				Sources []struct {
					Title string `json:"title"`
				} `json:"sources"`
			}
			if err := json.NewDecoder(r.Body).Decode(&payload); err != nil {
				t.Error(err)
				return
			}
			submissions.Add(1)
			mu.Lock()
			texts[payload.Batch] = payload.Sources[0].Title
			mu.Unlock()
			n := active.Add(1)
			for old := peak.Load(); n > old && !peak.CompareAndSwap(old, n); old = peak.Load() {
			}
			if n == 2 {
				readyOnce.Do(func() { close(ready) })
			}
			select {
			case <-ready:
			case <-time.After(3 * time.Second):
				t.Error("uploads were serialized")
			}
			active.Add(-1)
			respond(w, 200, map[string]string{"job_id": payload.Batch, "status": "pending"})
		case strings.HasSuffix(r.URL.Path, "/retry"):
			retries.Add(1)
			fail.Store(false)
			id := strings.TrimSuffix(strings.Split(r.URL.Path, "/jobs/")[1], "/retry")
			respond(w, 200, map[string]string{"job_id": id, "status": "pending"})
		case strings.Contains(r.URL.Path, "/jobs/"):
			id := strings.Split(r.URL.Path, "/jobs/")[1]
			mu.Lock()
			title := texts[id]
			mu.Unlock()
			if title == "slow" {
				select {
				case <-release:
				case <-r.Context().Done():
					return
				}
			}
			status := "prepared"
			if title == "broken" && fail.Load() {
				status = "failed"
			}
			respond(w, 200, map[string]string{"job_id": id, "status": status, "refined_text": "# " + title, "error": "fixture failure"})
		default:
			t.Errorf("unexpected endpoint %s", r.URL.Path)
			w.WriteHeader(500)
		}
	}))
	defer server.Close()
	c := defaultConfig()
	c.API = server.URL
	c.Token = "fixture"
	c.Concurrency = 2
	root, shared := t.TempDir(), t.TempDir()
	inv := Inventory{}
	for _, title := range []string{"fast", "slow", "broken"} {
		body := "historical " + title
		s := Source{ID: hashText(title), Title: title, Project: title, Agent: "document", Path: title + ".md", SHA: hashText(body), Chars: len(body), Status: "ready"}
		inv.Sources = append(inv.Sources, s)
		mustFile(t, filepath.Join(root, "raw", s.ID+".md"), body)
	}
	partial := make(chan []Product, 4)
	ctx := context.WithValue(context.Background(), productsContextKey{}, func(ps []Product) { partial <- append([]Product{}, ps...) })
	done := make(chan error, 1)
	go func() { _, err := compactInventory(ctx, c, inv, root, shared, func(string) {}); done <- err }()
	select {
	case ps := <-partial:
		if len(ps) == 0 {
			t.Fatal("missing partial result")
		}
	case <-time.After(5 * time.Second):
		releaseOnce.Do(func() { close(release) })
		t.Fatal("results were hidden until batch completion")
	}
	releaseOnce.Do(func() { close(release) })
	if err := <-done; err == nil {
		t.Fatal("partial failure reported success")
	}
	if peak.Load() != 2 {
		t.Fatalf("concurrency peak=%d", peak.Load())
	}
	var products []Product
	if err := readJSON(filepath.Join(root, "products.json"), &products); err != nil || len(products) != 3 {
		t.Fatalf("lost products: %+v %v", products, err)
	}
	products, err := compactInventory(context.Background(), c, inv, root, shared, func(string) {})
	if err != nil || len(products) != 3 || submissions.Load() != 3 || retries.Load() != 1 {
		t.Fatalf("retry lost receipts/results: %v submissions=%d retries=%d", err, submissions.Load(), retries.Load())
	}
}

func TestTransferCancellationStopsQueueAndKeepsCompletedResults(t *testing.T) {
	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()
	c := defaultConfig()
	c.Concurrency = 1
	var calls atomic.Int32
	tasks := []transferTask{}
	for i := range 5 {
		tasks = append(tasks, transferTask{fmt.Sprint(i), func(ctx context.Context) ([]Product, error) {
			calls.Add(1)
			return []Product{{ID: "done", Status: "approved"}}, nil
		}})
	}
	saved := 0
	err := runTransfers(ctx, c, "upload", tasks, func(ps []Product) error { saved += len(ps); cancel(); return nil }, func(string) {})
	if !errors.Is(err, context.Canceled) || saved < 1 || calls.Load() > 2 {
		t.Fatalf("cancel failed: %v saved=%d calls=%d", err, saved, calls.Load())
	}
}

func TestTransferProgressAvailableWhileRunning(t *testing.T) {
	t.Setenv("HOME", t.TempDir())
	t.Setenv("USERPROFILE", t.TempDir())
	a, err := newApp(t.TempDir())
	if err != nil {
		t.Fatal(err)
	}
	ready, release := make(chan struct{}), make(chan struct{})
	if err := a.start("upload", func(ctx context.Context, c Config) error {
		reportProgress(ctx, "确认入库", 2, 5, "file.md", "项")
		reportDetail(ctx, "服务端处理中", "")
		close(ready)
		<-release
		return errors.New("fixture")
	}); err != nil {
		t.Fatal(err)
	}
	<-ready
	a.mu.Lock()
	j := a.job
	a.mu.Unlock()
	close(release)
	if j.Status != "running" || j.Progress.Completed != 2 || j.Progress.Total != 5 || j.StartedAt.IsZero() {
		t.Fatalf("missing live progress: %+v", j)
	}
	deadline := time.Now().Add(time.Second)
	for time.Now().Before(deadline) {
		a.mu.Lock()
		j = a.job
		a.mu.Unlock()
		if j.Status != "running" {
			break
		}
		time.Sleep(time.Millisecond)
	}
	if j.Status != "failed" || j.FinishedAt == nil || j.Progress.Completed != 2 {
		t.Fatalf("lost failed progress: %+v", j)
	}
}

func TestConcurrentCommitContinuesAfterFailureAndResumesPendingJob(t *testing.T) {
	var mu sync.Mutex
	committed := map[string]bool{}
	polls := map[string]int{}
	ready := make(chan struct{})
	var calls atomic.Int32
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		id := strings.Split(r.URL.Path, "/jobs/")[1]
		id = strings.TrimSuffix(id, "/commit")
		if r.Method == "POST" {
			mu.Lock()
			committed[id] = true
			mu.Unlock()
			if calls.Add(1) == 2 {
				close(ready)
			}
			select {
			case <-ready:
			case <-time.After(3 * time.Second):
				t.Error("commits were serialized")
			}
			if id == "bad" {
				w.WriteHeader(503)
				return
			}
			respond(w, 200, map[string]string{"job_id": id, "status": "pending"})
			return
		}
		mu.Lock()
		status := "prepared"
		if committed[id] {
			status = "completed"
			if id == "bad" {
				polls[id]++
				if polls[id] == 1 {
					status = "pending"
				}
			}
		}
		mu.Unlock()
		respond(w, 200, map[string]string{"job_id": id, "status": status, "refined_text": "checked " + id})
	}))
	defer server.Close()
	c := defaultConfig()
	c.API = server.URL
	c.Token = "fixture"
	c.Concurrency = 2
	root := t.TempDir()
	products := []Product{}
	for _, id := range []string{"bad", "good"} {
		body := "checked " + id
		products = append(products, Product{ID: id, Title: id, Status: "approved", SHA: hashText(body), JobID: id, Target: server.URL + "/" + c.Bank})
		mustFile(t, filepath.Join(root, "products", id+".md"), body)
	}
	if err := uploadProducts(context.Background(), c, products, root, root, func(string) {}); err == nil {
		t.Fatal("submission failure was hidden")
	}
	if err := readJSON(filepath.Join(root, "products.json"), &products); err != nil {
		t.Fatal(err)
	}
	if products[0].UploadStatus != "failed" || products[1].UploadStatus != "completed" {
		t.Fatalf("partial commit results lost: %+v", products)
	}
	if err := uploadProducts(context.Background(), c, products, root, root, func(string) {}); err != nil {
		t.Fatal("pending commit could not resume", err)
	}
	if calls.Load() != 2 {
		t.Fatalf("duplicate commit calls=%d", calls.Load())
	}
	if err := readJSON(filepath.Join(root, "products.json"), &products); err != nil || products[0].UploadStatus != "completed" {
		t.Fatalf("resumed result not saved: %+v %v", products, err)
	}
}
