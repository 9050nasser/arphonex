<?php

declare(strict_types=1);

namespace ArPhonex;

/**
 * ArPhonex v0.3 — Lightweight, deterministic, O(n) Arabic & Cross-Script phonetic encoding.
 *
 * Zero external dependencies (requires standard ext-mbstring / PCRE UTF-8).
 */
final class ArPhonex
{
    public const VERSION = '0.3.0';

    private const ORTHO_MAP = [
        'أ' => 'ا', 'إ' => 'ا', 'آ' => 'ا', 'ٱ' => 'ا',
        'ة' => 'ه', 'ہ' => 'ه', 'ھ' => 'ه',
        'ى' => 'ي', 'ی' => 'ي',
        'ؤ' => 'ء', 'ئ' => 'ء',
        'ک' => 'ك',
    ];

    private const COMPOUND_PREFIXES = [
        'عبد' => 'عبد',
        'ابو' => 'ابو',
        'ابي' => 'ابو',
        'ام'  => 'ام',
        'ذو'  => 'ذو',
        'ذي'  => 'ذو',
    ];

    private const AL_EXCEPTIONS = ['الله' => true];

    private const PHONETIC_MAP = [
        'ا' => 'A', 'ع' => 'A', 'ء' => 'A',
        'ب' => 'B', 'ت' => 'T', 'ط' => 'T',
        'س' => 'S', 'ص' => 'S', 'ث' => 'S',
        'ج' => 'J', 'ش' => 'X',
        'ح' => 'H', 'ه' => 'H',
        'خ' => 'G', 'غ' => 'G',
        'د' => 'D', 'ض' => 'D',
        'ز' => 'Z', 'ذ' => 'Z', 'ظ' => 'Z',
        'ر' => 'R', 'ف' => 'F',
        'ك' => 'K', 'ق' => 'K',
        'ل' => 'L', 'م' => 'M', 'ن' => 'N',
        'و' => 'W', 'ي' => 'Y',
    ];

    private const INTERNAL_SKIP = ['ا' => true, 'و' => true, 'ي' => true, 'ء' => true];

    private const LATIN_COMPOUND_PREFIXES = [
        'abd' => 'abd', 'abdel' => 'abdl', 'abdal' => 'abdl', 'abdul' => 'abdl',
        'abu' => 'abu', 'abo' => 'abu', 'abi' => 'abu',
        'umm' => 'um', 'um' => 'um', 'om' => 'um',
    ];

    private const LATIN_ARTICLES = ['al' => true, 'el' => true, 'ul' => true];
    private const LATIN_AL_EXCEPTIONS = ['allah' => true, 'alaa' => true, 'ali' => true];
    private const LATIN_VOWELS = ['a' => true, 'e' => true, 'i' => true, 'o' => true, 'u' => true];

    private const LATIN_DIGRAPHS = [
        'kh' => 'G', 'gh' => 'G',
        'sh' => 'X', 'ch' => 'X',
        'th' => 'S', 'dh' => 'Z', 'ph' => 'F',
    ];

    private const LATIN_SINGLE = [
        'b' => 'B', 'p' => 'B', 't' => 'T', 's' => 'S',
        'j' => 'J', 'g' => 'J', 'h' => 'H', 'x' => 'X',
        'd' => 'D', 'z' => 'Z', 'r' => 'R', 'f' => 'F',
        'v' => 'F', 'k' => 'K', 'q' => 'K', 'c' => 'K',
        'l' => 'L', 'm' => 'M', 'n' => 'N', 'w' => 'W', 'y' => 'Y',
    ];

    public static function encode(
        string $text,
        int $maxLength = 8,
        bool $perWord = true,
        bool $crossScript = false
    ): string {
        if ($text === '' || $maxLength <= 0) {
            return '';
        }

        $normalized = (string) preg_replace('/[\x{064B}-\x{065F}\x{0670}\x{0640}]/u', '', $text);
        $normalized = strtr($normalized, self::ORTHO_MAP);

        if (!$crossScript) {
            $cleaned = trim((string) preg_replace('/[^ءابتثجحخدذرزسشصضطظعغفقكلمنهوي\s]+/u', ' ', $normalized));
            if ($cleaned === '') {
                return '';
            }
            $rawWords = preg_split('/\s+/u', $cleaned, -1, PREG_SPLIT_NO_EMPTY);
            if (!is_array($rawWords) || $rawWords === []) {
                return '';
            }
            $words = self::processArabicWords($rawWords);
            if (!$perWord) {
                return self::encodeArabicToken(implode('', $words), $maxLength);
            }
            $encoded = [];
            foreach ($words as $w) {
                $key = self::encodeArabicToken($w, $maxLength);
                if ($key !== '') {
                    $encoded[] = $key;
                }
            }
            return implode(' ', $encoded);
        }

        $cleaned = trim((string) preg_replace("/[^ءابتثجحخدذرزسشصضطظعغفقكلمنهويa-zA-Z'\\-\\s]+/u", ' ', $normalized));
        if ($cleaned === '') {
            return '';
        }
        $rawTokens = preg_split('/\s+/u', $cleaned, -1, PREG_SPLIT_NO_EMPTY);
        if (!is_array($rawTokens) || $rawTokens === []) {
            return '';
        }

        $keys = [];
        $n = count($rawTokens);
        $i = 0;
        while ($i < $n) {
            if (preg_match('/[ءابتثجحخدذرزسشصضطظعغفقكلمنهوي]/u', $rawTokens[$i]) === 1) {
                $arRun = [];
                while ($i < $n && preg_match('/[ءابتثجحخدذرزسشصضطظعغفقكلمنهوي]/u', $rawTokens[$i]) === 1) {
                    $arOnly = (string) preg_replace('/[^ءابتثجحخدذرزسشصضطظعغفقكلمنهوي]+/u', '', $rawTokens[$i]);
                    if ($arOnly !== '') {
                        $arRun[] = $arOnly;
                    }
                    $i++;
                }
                foreach (self::processArabicWords($arRun) as $w) {
                    $k = self::encodeArabicToken($w, $maxLength);
                    if ($k !== '') {
                        $keys[] = $k;
                    }
                }
            } else {
                $latRun = [];
                while ($i < $n && preg_match('/[ءابتثجحخدذرزسشصضطظعغفقكلمنهوي]/u', $rawTokens[$i]) !== 1) {
                    $latClean = trim(strtolower($rawTokens[$i]), "-'");
                    if ($latClean !== '') {
                        $latRun[] = $latClean;
                    }
                    $i++;
                }
                foreach (self::mergeLatinCompounds($latRun) as $w) {
                    $k = self::encodeLatinToken($w, $maxLength);
                    if ($k !== '') {
                        $keys[] = $k;
                    }
                }
            }
        }

        if (!$perWord) {
            $joined = implode('', $keys);
            if ($joined === '') {
                return '';
            }
            $out = $joined[0];
            $len = strlen($joined);
            for ($j = 1; $j < $len && strlen($out) < $maxLength; $j++) {
                if ($joined[$j] !== $out[strlen($out) - 1]) {
                    $out .= $joined[$j];
                }
            }
            return $out;
        }

        return implode(' ', $keys);
    }

    public static function match(
        string $a,
        string $b,
        int $maxLength = 8,
        bool $perWord = true,
        bool $crossScript = false
    ): bool {
        $ka = self::encode($a, $maxLength, $perWord, $crossScript);
        $kb = self::encode($b, $maxLength, $perWord, $crossScript);
        return $ka !== '' && $ka === $kb;
    }

    public static function similarity(
        string $a,
        string $b,
        int $maxLength = 8,
        bool $perWord = true,
        bool $crossScript = false
    ): float {
        $sa = trim($a);
        $sb = trim($b);
        if ($sa === '' || $sb === '') {
            return 0.0;
        }
        if ($sa === $sb) {
            return 1.0;
        }
        $ka = self::encode($sa, $maxLength, $perWord, $crossScript);
        $kb = self::encode($sb, $maxLength, $perWord, $crossScript);
        if ($ka === '' || $kb === '') {
            return 0.0;
        }
        $maxRaw = max(mb_strlen($sa, 'UTF-8'), mb_strlen($sb, 'UTF-8'));
        $rawSim = 1.0 - (self::levenshteinUtf8($sa, $sb) / $maxRaw);
        if ($ka === $kb) {
            return round(0.70 + 0.30 * $rawSim, 4);
        }
        $maxK = max(strlen($ka), strlen($kb));
        $keySim = 1.0 - (levenshtein($ka, $kb) / $maxK);
        return round(0.65 * $keySim, 4);
    }

    /**
     * @param iterable<string> $candidates
     * @return list<array{name: string, score: float}>
     */
    public static function search(
        string $query,
        iterable $candidates,
        int $topK = 5,
        int $maxLength = 8,
        bool $crossScript = false
    ): array {
        $qKey = self::encode($query, $maxLength, true, $crossScript);
        if ($qKey === '' || $topK <= 0) {
            return [];
        }
        $qTokens = explode(' ', $qKey);
        $matched = [];
        foreach ($candidates as $cand) {
            $cKey = self::encode($cand, $maxLength, true, $crossScript);
            if ($cKey === '') {
                continue;
            }
            $cTokens = explode(' ', $cKey);
            $allMatch = true;
            foreach ($qTokens as $qt) {
                $found = false;
                foreach ($cTokens as $ct) {
                    if (str_starts_with($ct, $qt)) {
                        $found = true;
                        break;
                    }
                }
                if (!$found) {
                    $allMatch = false;
                    break;
                }
            }
            if ($allMatch) {
                $matched[] = [
                    'name' => $cand,
                    'score' => self::similarity($query, $cand, $maxLength, true, $crossScript),
                ];
            }
        }
        usort($matched, static fn(array $x, array $y): int => $y['score'] <=> $x['score']);
        return array_slice($matched, 0, $topK);
    }

    /** @param list<string> $rawWords @return list<string> */
    private static function processArabicWords(array $rawWords): array
    {
        $words = [];
        $count = count($rawWords);
        $i = 0;
        while ($i < $count) {
            $w = $rawWords[$i];
            if (isset(self::COMPOUND_PREFIXES[$w]) && $i + 1 < $count) {
                $w = self::COMPOUND_PREFIXES[$w] . $rawWords[$i + 1];
                $i += 2;
            } else {
                $i += 1;
            }
            if (mb_strlen($w, 'UTF-8') > 3 && str_starts_with($w, 'ال') && !isset(self::AL_EXCEPTIONS[$w])) {
                $w = mb_substr($w, 2, null, 'UTF-8');
            }
            $words[] = $w;
        }
        return $words;
    }

    private static function encodeArabicToken(string $token, int $maxLength): string
    {
        if ($token === '' || $maxLength <= 0) {
            return '';
        }
        $chars = preg_split('//u', $token, -1, PREG_SPLIT_NO_EMPTY);
        if (!is_array($chars) || $chars === []) {
            return '';
        }
        $firstCode = self::PHONETIC_MAP[$chars[0]] ?? null;
        if ($firstCode === null) {
            return '';
        }
        if ($maxLength === 1) {
            return $firstCode;
        }
        $out = $firstCode;
        $len = 1;
        $prev = $firstCode;
        $total = count($chars);
        for ($i = 1; $i < $total; $i++) {
            $ch = $chars[$i];
            if (isset(self::INTERNAL_SKIP[$ch])) {
                continue;
            }
            $code = self::PHONETIC_MAP[$ch] ?? null;
            if ($code === null || $code === $prev) {
                continue;
            }
            $out .= $code;
            $len++;
            if ($len === $maxLength) {
                break;
            }
            $prev = $code;
        }
        return $out;
    }

    /** @param list<string> $words @return list<string> */
    private static function mergeLatinCompounds(array $words): array
    {
        $merged = [];
        $n = count($words);
        $i = 0;
        while ($i < $n) {
            $w = $words[$i];
            if (isset(self::LATIN_COMPOUND_PREFIXES[$w]) && $i + 1 < $n) {
                $canonical = self::LATIN_COMPOUND_PREFIXES[$w];
                $nxt = $words[$i + 1];
                if ($canonical === 'abd' && isset(self::LATIN_ARTICLES[$nxt]) && $i + 2 < $n) {
                    $merged[] = 'abdl' . $words[$i + 2];
                    $i += 3;
                    continue;
                }
                $merged[] = $canonical . $nxt;
                $i += 2;
            } elseif (isset(self::LATIN_ARTICLES[$w]) && $i + 1 < $n) {
                $merged[] = $words[$i + 1];
                $i += 2;
            } else {
                $merged[] = $w;
                $i += 1;
            }
        }
        return $merged;
    }

    private static function encodeLatinToken(string $token, int $maxLength): string
    {
        $w = str_replace(['-', "'"], '', strtolower($token));
        if ($w === '' || $maxLength <= 0) {
            return '';
        }
        if (strlen($w) > 4 && (str_starts_with($w, 'al') || str_starts_with($w, 'el')) && !isset(self::LATIN_AL_EXCEPTIONS[$w])) {
            $w = substr($w, 2);
        }
        foreach (['abdel', 'abdul', 'abdal'] as $pref) {
            if (str_starts_with($w, $pref) && strlen($w) > strlen($pref)) {
                $w = 'abdl' . substr($w, strlen($pref));
                break;
            }
        }
        $out = '';
        $prev = '';
        $n = strlen($w);
        $i = 0;
        while ($i < $n && strlen($out) < $maxLength) {
            if ($i + 1 < $n) {
                $dg = substr($w, $i, 2);
                if (isset(self::LATIN_DIGRAPHS[$dg])) {
                    $code = self::LATIN_DIGRAPHS[$dg];
                    if ($code !== $prev) {
                        $out .= $code;
                        $prev = $code;
                    }
                    $i += 2;
                    continue;
                }
            }
            $ch = $w[$i];
            if ($i === 0) {
                if (isset(self::LATIN_VOWELS[$ch])) {
                    $code = 'A';
                } elseif ($ch === 'c' && $i + 1 < $n && str_contains('eiy', $w[$i + 1])) {
                    $code = 'S';
                } else {
                    $code = self::LATIN_SINGLE[$ch] ?? '';
                }
                if ($code !== '') {
                    $out .= $code;
                    $prev = $code;
                }
                $i++;
                continue;
            }
            if (isset(self::LATIN_VOWELS[$ch]) || $ch === 'w' || $ch === 'y') {
                $i++;
                continue;
            }
            if ($ch === 'c' && $i + 1 < $n && str_contains('eiy', $w[$i + 1])) {
                $code = 'S';
            } else {
                $code = self::LATIN_SINGLE[$ch] ?? '';
            }
            if ($code !== '' && $code !== $prev) {
                $out .= $code;
                $prev = $code;
            }
            $i++;
        }
        return $out;
    }

    private static function levenshteinUtf8(string $a, string $b): int
    {
        $ca = preg_split('//u', $a, -1, PREG_SPLIT_NO_EMPTY) ?: [];
        $cb = preg_split('//u', $b, -1, PREG_SPLIT_NO_EMPTY) ?: [];
        $m = count($ca);
        $n = count($cb);
        if ($m === 0) {
            return $n;
        }
        if ($n === 0) {
            return $m;
        }
        $prev = range(0, $n);
        for ($i = 1; $i <= $m; $i++) {
            $curr = [$i];
            for ($j = 1; $j <= $n; $j++) {
                $cost = $ca[$i - 1] === $cb[$j - 1] ? 0 : 1;
                $curr[$j] = min($curr[$j - 1] + 1, $prev[$j] + 1, $prev[$j - 1] + $cost);
            }
            $prev = $curr;
        }
        return $prev[$n];
    }
}
