package main

import (
	"crypto/subtle"
	"encoding/hex"
	"errors"
	"os"
	"path/filepath"
)

type pageTokenSet struct {
	Token    string   `json:"token"`
	Previous []string `json:"previous,omitempty"`
}

func localPageTokens(root string) (pageTokenSet, error) {
	path := filepath.Join(root, "page-token.json")
	var tokens pageTokenSet
	err := readJSON(path, &tokens)
	if errors.Is(err, os.ErrNotExist) {
		tokens.Token = randomToken()
		if err := atomicJSON(path, tokens); err != nil {
			return tokens, err
		}
	} else if err != nil {
		return tokens, err
	}
	for _, token := range append([]string{tokens.Token}, tokens.Previous...) {
		b, err := hex.DecodeString(token)
		if err != nil || len(b) != 32 {
			return tokens, errors.New("本地页面授权文件无效")
		}
	}
	return tokens, nil
}

func (a *App) validPageToken(token string) bool {
	valid := subtle.ConstantTimeCompare([]byte(token), []byte(a.token))
	for _, previous := range a.previousPageTokens {
		valid |= subtle.ConstantTimeCompare([]byte(token), []byte(previous))
	}
	return valid == 1
}
