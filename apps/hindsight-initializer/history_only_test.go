package main

import (
	"context"
	"os"
	"path/filepath"
	"testing"
)

func TestHistoryOnlyDiscoveryAndExtraction(t *testing.T) {
	root := t.TempDir()
	for _, variable := range []string{"CODEX_HOME", "CLAUDE_CONFIG_DIR", "HERMES_HOME"} {
		t.Setenv(variable, "")
	}
	c := defaultConfig()
	c.AgentHistoryOnly = true
	for _, name := range []string{"codex", "claude", "hermes"} {
		c.Agents[name] = AgentConfig{true, filepath.Join(root, "."+name)}
	}
	c.Roots = []string{filepath.Join(root, "docs")}
	transcript := `{"role":"user","content":"Keep this conversation history."}`
	histories := []string{
		".codex/sessions/one.jsonl", ".codex/archived_sessions/old.jsonl",
		".claude/projects/work/two.jsonl", ".hermes/sessions/three.jsonl",
		".hermes/profiles/work/sessions/four.jsonl",
	}
	for _, path := range histories {
		oldFile(t, filepath.Join(root, filepath.FromSlash(path)), transcript)
	}
	for _, path := range []string{"docs/note.md", ".hermes/memories/note.md", ".hermes/profiles/work/memories/note.md", ".codex/other/private.jsonl"} {
		oldFile(t, filepath.Join(root, filepath.FromSlash(path)), "must not extract")
	}
	// Discovery also recognizes a profile database, without reading its body.
	db := filepath.Join(root, ".hermes/profiles/work/state.db")
	oldFile(t, db, "metadata only")
	inv, err := discoverSources(context.Background(), c, []string{root}, nil, func(string) {}, nil)
	if err != nil || len(inv.Sources) != len(histories)+1 {
		t.Fatalf("history discovery: %+v, %v", inv, err)
	}
	for _, s := range inv.Sources {
		if s.Agent == "document" || !agentHistoryPath(s.Agent, c.Agents[s.Agent].Path, s.Path, false) {
			t.Fatalf("non-history source: %+v", s)
		}
	}
	// Direct extraction must include environment homes and profile transcripts.
	c.Agents["hermes"] = AgentConfig{true, filepath.Join(root, "missing-hermes")}
	// Keep the deliberately invalid DB out of extraction; its discovery is tested above.
	t.Setenv("HERMES_HOME", filepath.Join(root, ".hermes"))
	if err := os.Remove(db); err != nil {
		t.Fatal(err)
	}
	result, err := scanLocal(context.Background(), c, t.TempDir(), func(string) {})
	if err != nil || len(result.Sources) != len(histories) {
		t.Fatalf("history extraction: %+v, %v", result, err)
	}
	for _, s := range result.Sources {
		if s.Agent == "document" || s.Status != "ready" || s.Chars == 0 {
			t.Fatalf("invalid extraction: %+v", s)
		}
	}
	key := c.scopeKey()
	c.AgentHistoryOnly = false
	if c.scopeKey() == key {
		t.Fatal("scope key did not change")
	}
	c.AgentHistoryOnly = true
	state := t.TempDir()
	if err := saveConfig(state, c); err != nil {
		t.Fatal(err)
	}
	reloaded, err := loadConfig(state)
	if err != nil || !reloaded.AgentHistoryOnly {
		t.Fatalf("scope not persisted: %v", err)
	}
}
