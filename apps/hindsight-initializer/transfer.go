package main

import (
	"context"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"sort"
	"strings"
	"sync"
)

type productsContextKey struct{}

func publishProducts(ctx context.Context, ps []Product) {
	if fn, ok := ctx.Value(productsContextKey{}).(func([]Product)); ok {
		fn(ps)
	}
}

type transferTask struct {
	title string
	run   func(context.Context) ([]Product, error)
}

// A single collector owns persistence and progress; workers own individual task files.
func runTransfers(ctx context.Context, c Config, stage string, tasks []transferTask, save func([]Product) error, log func(string)) error {
	reportProgress(ctx, stage, 0, len(tasks), "", "项")
	type result struct {
		title    string
		products []Product
		err      error
	}
	queue := make(chan int)
	results := make(chan result)
	var workers sync.WaitGroup
	var activeMu sync.Mutex
	active := map[int]string{}
	updateActive := func(id int, title, detail string, remove bool) {
		activeMu.Lock()
		defer activeMu.Unlock()
		if remove {
			delete(active, id)
		} else {
			active[id] = title + "：" + detail
		}
		labels := make([]string, 0, len(active))
		for _, detail := range active {
			labels = append(labels, detail)
		}
		sort.Strings(labels)
		reportWaiting(ctx, strings.Join(labels, "；"))
	}
	for range min(c.workers(), len(tasks)) {
		workers.Go(func() {
			for id := range queue {
				task := tasks[id]
				if ctx.Err() != nil {
					continue
				}
				log("开始处理：" + task.title)
				updateActive(id, task.title, "提交中", false)
				taskCtx := withProgress(ctx, func(e progressEvent) {
					if e.detailOnly {
						updateActive(id, task.title, e.Detail, false)
					}
				})
				ps, err := task.run(taskCtx)
				updateActive(id, task.title, "", true)
				results <- result{task.title, ps, err}
			}
		})
	}
	go func() {
		defer close(queue)
		for id := range tasks {
			select {
			case queue <- id:
			case <-ctx.Done():
				return
			}
		}
	}()
	go func() { workers.Wait(); close(results) }()
	done, failed := 0, 0
	var errs []error
	for r := range results {
		done++
		if r.err == nil {
			for _, p := range r.products {
				if p.Status != "approved" {
					r.err = fmt.Errorf("成品待复核：%s", p.Reason)
					break
				}
			}
		}
		if err := save(r.products); err != nil {
			r.err = errors.Join(r.err, err)
		}
		if r.err != nil {
			failed++
			errs = append(errs, fmt.Errorf("%s：%w", r.title, r.err))
			log("处理失败：" + r.title + "：" + r.err.Error())
		} else {
			log("处理完成：" + r.title)
		}
		reportProgress(ctx, stage, done, len(tasks), r.title, "项")
		reportDetail(ctx, fmt.Sprintf("并发上限 %d · 成功 %d · 失败 %d · 待完成 %d", c.workers(), done-failed, failed, len(tasks)-done), r.title)
	}
	if ctx.Err() != nil {
		return ctx.Err()
	}
	return errors.Join(errs...)
}
func isSession(s Source) bool {
	return s.SessionID != "" || (s.Agent != "document" && strings.ToLower(filepath.Ext(s.Path)) != ".md")
}

// Keep archive grouping and signatures unchanged so existing receipts remain reusable.
func transferInventories(inv Inventory, root string) []Inventory {
	var units []Inventory
	groups := map[string][]Source{}
	for _, s := range inv.Sources {
		if s.Status != "ready" {
			continue
		}
		if isSession(s) {
			units = append(units, Inventory{Sources: []Source{s}})
		} else {
			groups[s.Project] = append(groups[s.Project], s)
		}
	}
	sort.Slice(units, func(i, j int) bool { return units[i].Sources[0].ID < units[j].Sources[0].ID })
	keys := make([]string, 0, len(groups))
	for k := range groups {
		keys = append(keys, k)
	}
	sort.Strings(keys)
	for _, key := range keys {
		entries := groups[key]
		sort.Slice(entries, func(i, j int) bool { return entries[i].ID < entries[j].ID })
		batch := []Source{}
		var size int64
		for _, s := range entries {
			n := s.Bytes
			if info, err := os.Stat(filepath.Join(root, "raw", s.ID+".md")); err == nil {
				n = info.Size()
			}
			if len(batch) > 0 && (len(batch) >= 20 || size+n > 120000) {
				units = append(units, Inventory{Sources: batch})
				batch = []Source{}
				size = 0
			}
			batch = append(batch, s)
			size += n
		}
		if len(batch) > 0 {
			units = append(units, Inventory{Sources: batch})
		}
	}
	return units
}
func failedProduct(unit Inventory, err error) Product {
	ids := []string{}
	signature := ""
	refs := map[string]Source{}
	input := 0
	for i, s := range unit.Sources {
		ids = append(ids, s.ID)
		signature += s.ID + ":" + s.SHA + "\n"
		refs[fmt.Sprintf("S%d", i+1)] = s
		input += s.Chars
	}
	id := hashText(signature)
	if len(unit.Sources) == 1 && isSession(unit.Sources[0]) {
		s := unit.Sources[0]
		id = hashText(s.ID + ":" + s.SHA)
	}
	return Product{ID: id, Title: unit.Sources[0].Title, SourceIDs: ids, References: refs, Input: input, Status: "review_required", Reason: err.Error()}
}
func mergeProducts(products, updates []Product) []Product {
	for _, p := range updates {
		found := false
		for i, old := range products {
			if old.ID == p.ID {
				products[i] = p
				found = true
				break
			}
		}
		if !found {
			products = append(products, p)
		}
	}
	return products
}
func compactInventory(ctx context.Context, c Config, inv Inventory, root, sharedRoot string, log func(string)) ([]Product, error) {
	if err := c.validate(true, false); err != nil {
		return nil, err
	}
	if _, err := clientSourceID(sharedRoot); err != nil {
		return nil, err
	}
	units := transferInventories(inv, root)
	// Check capabilities before any selected source is uploaded.
	for _, unit := range units {
		if isSession(unit.Sources[0]) {
			var caps struct {
				SessionPreview bool `json:"session_preview"`
			}
			if err := requestJSON(ctx, "GET", ingestURL(c, "/capabilities"), c.Token, nil, &caps); err != nil {
				return nil, err
			}
			if !caps.SessionPreview {
				return nil, errors.New("服务端不支持历史会话预览确认，请先升级服务端；未上传会话")
			}
			break
		}
	}
	products := []Product{}
	if err := readJSON(filepath.Join(root, "products.json"), &products); err != nil && !errors.Is(err, os.ErrNotExist) {
		return nil, err
	}
	tasks := []transferTask{}
	for _, unit := range units {
		tasks = append(tasks, transferTask{unit.Sources[0].Title, func(taskCtx context.Context) ([]Product, error) {
			ps, err := compactInventorySerial(taskCtx, c, unit, root, sharedRoot, log)
			if err != nil && len(ps) == 0 {
				ps = []Product{failedProduct(unit, err)}
			}
			return ps, err
		}})
	}
	err := runTransfers(ctx, c, "上传来源与服务端处理", tasks, func(ps []Product) error {
		products = mergeProducts(products, ps)
		if err := atomicJSON(filepath.Join(root, "products.json"), products); err != nil {
			return err
		}
		publishProducts(ctx, products)
		return nil
	}, log)
	return products, err
}
func uploadProducts(ctx context.Context, c Config, products []Product, root, sharedRoot string, log func(string)) error {
	if err := c.validate(true, false); err != nil {
		return err
	}
	products = append([]Product{}, products...)
	tasks := []transferTask{}
	for _, p := range products {
		if p.Status != "approved" || p.UploadStatus == "completed" {
			continue
		}
		tasks = append(tasks, transferTask{p.Title, func(taskCtx context.Context) ([]Product, error) {
			err := uploadProductsSerial(taskCtx, c, []Product{p}, root, sharedRoot, log)
			p.UploadStatus = "completed"
			p.Reason = ""
			if err != nil {
				p.UploadStatus = "failed"
				p.Reason = err.Error()
			}
			return []Product{p}, err
		}})
	}
	if len(tasks) == 0 {
		return errors.New("没有待确认入库的成品")
	}
	return runTransfers(ctx, c, "确认入库与服务端核验", tasks, func(ps []Product) error {
		products = mergeProducts(products, ps)
		if err := atomicJSON(filepath.Join(root, "products.json"), products); err != nil {
			return err
		}
		publishProducts(ctx, products)
		return nil
	}, log)
}
func resumeReceipt(ctx context.Context, c Config, path string, job *RemoteJob) error {
	if err := readJSON(path, job); err != nil {
		if errors.Is(err, os.ErrNotExist) {
			return nil
		}
		return err
	}
	if job.ID == "" {
		return nil
	}
	var current RemoteJob
	if err := requestJSON(ctx, "GET", ingestURL(c, "/jobs/"+job.ID+"?preview=true"), c.Token, nil, &current); err != nil {
		return err
	}
	if current.ID != job.ID {
		return errors.New("远端任务身份不匹配")
	}
	if current.Status == "failed" || current.Status == "degraded" {
		var retried RemoteJob
		if err := requestJSON(ctx, "POST", ingestURL(c, "/jobs/"+job.ID+"/retry"), c.Token, map[string]any{}, &retried); err != nil {
			return err
		}
		if retried.ID != job.ID {
			return errors.New("远端重试任务身份不匹配")
		}
	}
	return nil
}
