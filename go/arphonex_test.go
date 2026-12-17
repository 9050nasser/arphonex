package arphonex

import (
	"encoding/json"
	"os"
	"path/filepath"
	"testing"
)

type goldenSuite struct {
	EquivalentPairs []struct {
		A        string `json:"a"`
		B        string `json:"b"`
		Expected string `json:"expected"`
		Category string `json:"category"`
	} `json:"equivalent_pairs"`
	NegativePairs []struct {
		A         string `json:"a"`
		ExpectedA string `json:"expected_a"`
		B         string `json:"b"`
		ExpectedB string `json:"expected_b"`
		Category  string `json:"category"`
	} `json:"negative_pairs"`
	SingleCases []struct {
		Input     string `json:"input"`
		Expected  string `json:"expected"`
		MaxLength int    `json:"max_length"`
		PerWord   bool   `json:"per_word"`
		Category  string `json:"category"`
	} `json:"single_cases"`
}

func TestGoldenSuite(t *testing.T) {
	data, err := os.ReadFile(filepath.Join("..", "test_vectors.json"))
	if err != nil {
		t.Fatalf("failed to read test_vectors.json: %v", err)
	}
	var suite goldenSuite
	if err := json.Unmarshal(data, &suite); err != nil {
		t.Fatalf("failed to parse test_vectors.json: %v", err)
	}

	for _, c := range suite.EquivalentPairs {
		if got := Encode(c.A, 8, true); got != c.Expected {
			t.Errorf("equiv A (%s): got %q, want %q", c.A, got, c.Expected)
		}
		if got := Encode(c.B, 8, true); got != c.Expected {
			t.Errorf("equiv B (%s): got %q, want %q", c.B, got, c.Expected)
		}
		if !Match(c.A, c.B, 8) {
			t.Errorf("Match(%q, %q) = false, want true", c.A, c.B)
		}
	}

	for _, c := range suite.NegativePairs {
		ga := Encode(c.A, 8, true)
		gb := Encode(c.B, 8, true)
		if ga != c.ExpectedA || gb != c.ExpectedB || ga == gb {
			t.Errorf("negative (%s=%s, %s=%s), want (%s, %s)", c.A, ga, c.B, gb, c.ExpectedA, c.ExpectedB)
		}
	}

	for _, c := range suite.SingleCases {
		if got := Encode(c.Input, c.MaxLength, c.PerWord); got != c.Expected {
			t.Errorf("single (%q, max=%d, pw=%v): got %q, want %q", c.Input, c.MaxLength, c.PerWord, got, c.Expected)
		}
	}
}
