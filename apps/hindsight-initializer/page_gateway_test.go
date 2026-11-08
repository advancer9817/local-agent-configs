package main

import (
	"net/http/httptest"
	"os"
	"path/filepath"
	"runtime"
	"strings"
	"testing"
)

func TestLocalPageGatewayAcceptsLoopbackForwarding(t *testing.T) {
	a, err := newApp(t.TempDir())
	if err != nil {
		t.Fatal(err)
	}
	a.host = "127.0.0.1:19081"
	tests := []struct {
		host, origin, token string
		want                int
	}{
		{"localhost:64561", "", a.token, 200},
		{"localhost:64561", "http://localhost:64561", a.token, 200},
		{a.host, "http://localhost:64561", a.token, 200},
		{"[::1]:64561", "http://[::1]:64561", a.token, 200},
		{"localhost:64561", "http://localhost:64561", "", 403},
		{"evil.example:64561", "", a.token, 403},
		{"localhost.evil.example:64561", "", a.token, 403},
		{"localhost:64561", "https://evil.example", a.token, 403},
		{"localhost:64561", "http://localhost:64561@evil.example", a.token, 403},
	}
	for _, tt := range tests {
		t.Run(tt.host+" "+tt.origin+" "+tt.token[:min(3, len(tt.token))], func(t *testing.T) {
			r := httptest.NewRequest("GET", "http://"+a.host+"/api/state", nil)
			r.Host = tt.host
			r.Header.Set("X-Setup-Token", tt.token)
			if tt.origin != "" {
				r.Header.Set("Origin", tt.origin)
			}
			w := httptest.NewRecorder()
			a.handler().ServeHTTP(w, r)
			if w.Code != tt.want {
				t.Fatalf("got %d want %d: %s", w.Code, tt.want, w.Body.String())
			}
			if strings.Contains(w.Body.String(), "mcp_token\":\""+a.cfg.Token) && a.cfg.Token != "" {
				t.Fatal("remote token exposed")
			}
		})
	}
}

func TestLocalPageTokenSurvivesRestart(t *testing.T) {
	root := t.TempDir()
	first, err := newApp(root)
	if err != nil {
		t.Fatal(err)
	}
	second, err := newApp(root)
	if err != nil {
		t.Fatal(err)
	}
	if first.token != second.token {
		t.Fatal("restarting invalidated the open local page")
	}
}

func TestLocalPageRecognizesPreviouslyIssuedToken(t *testing.T) {
	root := t.TempDir()
	current, previous := randomToken(), randomToken()
	if err := atomicJSON(filepath.Join(root, "page-token.json"), pageTokenSet{Token: current, Previous: []string{previous}}); err != nil {
		t.Fatal(err)
	}
	a, err := newApp(root)
	if err != nil {
		t.Fatal(err)
	}
	if !a.validPageToken(current) || !a.validPageToken(previous) || a.validPageToken(randomToken()) || a.validPageToken("") {
		t.Fatal("local page token validation failed")
	}
	info, err := os.Stat(filepath.Join(root, "page-token.json"))
	if err != nil {
		t.Fatal(err)
	}
	if runtime.GOOS != "windows" && info.Mode().Perm() != 0600 {
		t.Fatal("local page authorization must be private")
	}
}

func TestLocalPageProvidesItsOwnSessionAtRoot(t *testing.T) {
	a, err := newApp(t.TempDir())
	if err != nil {
		t.Fatal(err)
	}
	a.host = "127.0.0.1:42010"
	r := httptest.NewRequest("GET", "http://localhost:64214/", nil)
	r.Host = "localhost:64214"
	w := httptest.NewRecorder()
	a.handler().ServeHTTP(w, r)
	if w.Code != 200 || !strings.Contains(w.Body.String(), `name="setup-session" content="`+a.token+`"`) {
		t.Fatal("plain local URL did not initialize its page authorization")
	}
	if w.Header().Get("Cache-Control") != "no-store" {
		t.Fatal("page authorization must not be cached")
	}
}
