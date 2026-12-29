// Stands in for aws.exe and terraform.exe. Writes down what it was given.
package main

import (
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"strings"
)

func main() {
	name := strings.TrimSuffix(filepath.Base(os.Args[0]), ".exe")
	args := strings.Join(os.Args[1:], " ")
	cwd, _ := os.Getwd()
	line, _ := json.Marshal(map[string]any{"name": name, "args": os.Args[1:], "cwd": cwd, "region": os.Getenv("AWS_REGION")})
	f, _ := os.OpenFile(os.Getenv("STUB_LOG"), os.O_APPEND|os.O_CREATE|os.O_WRONLY, 0o644)
	f.Write(append(line, '\n'))
	f.Close()
	switch {
	case strings.Contains(args, "get-caller-identity"):
		fmt.Println(`{"Account":"123456789012","Arn":"arn:x"}`)
	case strings.Contains(args, "head-bucket"), strings.Contains(args, "get-parameter"):
		os.Exit(254)
	case name == "terraform" && strings.Contains(args, "output"):
		fmt.Println(`{"address":{"value":"https://x"},"web_bucket":{"value":"web-b"},"collector":{"value":"col"}}`)
	case strings.Contains(args, "fileb://"):
		for _, a := range os.Args {
			if strings.HasPrefix(a, "fileb://") {
				b, err := os.ReadFile(strings.TrimPrefix(a, "fileb://"))
				fmt.Fprintln(os.Stderr, "payload", string(b), err)
			}
		}
	}
}
