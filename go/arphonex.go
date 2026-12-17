// Package arphonex implements the ArPhonex v0.3 Arabic phonetic encoding algorithm.
// Strict O(n) time complexity with zero external dependencies.
package arphonex

import (
	"strings"
	"unicode"
)

var orthoMap = map[rune]rune{
	'أ': 'ا', 'إ': 'ا', 'آ': 'ا', 'ٱ': 'ا',
	'ة': 'ه', 'ہ': 'ه', 'ھ': 'ه',
	'ى': 'ي', 'ی': 'ي',
	'ؤ': 'ء', 'ئ': 'ء',
	'ک': 'ك',
}

var compoundPrefixes = map[string]string{
	"عبد": "عبد",
	"ابو": "ابو",
	"ابي": "ابو",
	"ام":  "ام",
	"ذو":  "ذو",
	"ذي":  "ذو",
}

var phoneticMap = map[rune]byte{
	'ا': 'A', 'ع': 'A', 'ء': 'A',
	'ب': 'B', 'ت': 'T', 'ط': 'T',
	'س': 'S', 'ص': 'S', 'ث': 'S',
	'ج': 'J', 'ش': 'X',
	'ح': 'H', 'ه': 'H',
	'خ': 'G', 'غ': 'G',
	'د': 'D', 'ض': 'D',
	'ز': 'Z', 'ذ': 'Z', 'ظ': 'Z',
	'ر': 'R', 'ف': 'F',
	'ك': 'K', 'ق': 'K',
	'ل': 'L', 'م': 'M', 'ن': 'N',
	'و': 'W', 'ي': 'Y',
}

func isDiacriticOrTatweel(r rune) bool {
	return (r >= 0x064B && r <= 0x065F) || r == 0x0670 || r == 0x0640
}

func isNormalizedArabic(r rune) bool {
	_, ok := phoneticMap[r]
	return ok
}

func isInternalSkip(r rune) bool {
	return r == 'ا' || r == 'و' || r == 'ي' || r == 'ء'
}

func encodeToken(token string, maxLength int) string {
	if token == "" || maxLength <= 0 {
		return ""
	}
	runes := []rune(token)
	firstCode, ok := phoneticMap[runes[0]]
	if !ok {
		return ""
	}
	if maxLength == 1 {
		return string(firstCode)
	}

	out := make([]byte, 1, maxLength)
	out[0] = firstCode
	prev := firstCode

	for _, r := range runes[1:] {
		if isInternalSkip(r) {
			continue
		}
		code, exists := phoneticMap[r]
		if !exists || code == prev {
			continue
		}
		out = append(out, code)
		if len(out) == maxLength {
			break
		}
		prev = code
	}
	return string(out)
}

// Encode converts Arabic text into a deterministic uppercase ASCII phonetic key.
func Encode(text string, maxLength int, perWord bool) string {
	if text == "" || maxLength <= 0 {
		return ""
	}

	// Stage 1: Strip diacritics/tatweel, normalize orthography, replace non-Arabic with space.
	var sb strings.Builder
	sb.Grow(len(text))
	for _, r := range text {
		if isDiacriticOrTatweel(r) {
			continue
		}
		if mapped, ok := orthoMap[r]; ok {
			r = mapped
		}
		if isNormalizedArabic(r) {
			sb.WriteRune(r)
		} else if unicode.IsSpace(r) {
			sb.WriteByte(' ')
		} else {
			sb.WriteByte(' ')
		}
	}

	rawWords := strings.Fields(sb.String())
	if len(rawWords) == 0 {
		return ""
	}

	// Stage 2: Merge compound prefixes and strip definite article 'ال'.
	words := make([]string, 0, len(rawWords))
	for i := 0; i < len(rawWords); {
		w := rawWords[i]
		if canonical, ok := compoundPrefixes[w]; ok && i+1 < len(rawWords) {
			w = canonical + rawWords[i+1]
			i += 2
		} else {
			i++
		}
		runes := []rune(w)
		if len(runes) > 3 && runes[0] == 'ا' && runes[1] == 'ل' && w != "الله" {
			w = string(runes[2:])
		}
		words = append(words, w)
	}

	// Stage 3 & 4: Phonetic mapping, compression, and truncation.
	if !perWord {
		return encodeToken(strings.Join(words, ""), maxLength)
	}

	encoded := make([]string, 0, len(words))
	for _, w := range words {
		if k := encodeToken(w, maxLength); k != "" {
			encoded = append(encoded, k)
		}
	}
	return strings.Join(encoded, " ")
}

// Match returns true if two strings share the same non-empty ArPhonex key.
func Match(a, b string, maxLength int) bool {
	ka := Encode(a, maxLength, true)
	kb := Encode(b, maxLength, true)
	return ka != "" && ka == kb
}
