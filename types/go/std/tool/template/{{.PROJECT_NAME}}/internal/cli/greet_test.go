package cli

import "testing"

func TestGreet(t *testing.T) {
	tests := []struct {
		name string
		in   string
		want string
	}{
		{"world", "world", "hello, world"},
		{"smith", "smith", "hello, smith"},
	}
	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			if got := greet(tt.in); got != tt.want {
				t.Errorf("greet(%q) = %q, want %q", tt.in, got, tt.want)
			}
		})
	}
}
