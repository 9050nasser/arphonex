<?php

declare(strict_types=1);

namespace ArPhonex;

/**
 * ArPhonex v0.2 — Lightweight, deterministic, O(n) Arabic phonetic encoding.
 *
 * Zero external dependencies (requires standard ext-mbstring / PCRE UTF-8).
 */
final class ArPhonex
{
    public const VERSION = '0.2.0';

    private const ORTHO_MAP = [
        'أ' => 'ا',
        'إ' => 'ا',
        'آ' => 'ا',
        'ٱ' => 'ا',
        'ة' => 'ه',
        'ہ' => 'ه',
        'ھ' => 'ه',
        'ى' => 'ي',
        'ی' => 'ي',
        'ؤ' => 'ء',
        'ئ' => 'ء',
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

    private const AL_EXCEPTIONS = [
        'الله' => true,
    ];

    private const PHONETIC_MAP = [
        'ا' => 'A',
        'ع' => 'A',
        'ء' => 'A',
        'ب' => 'B',
        'ت' => 'T',
        'ط' => 'T',
        'س' => 'S',
        'ص' => 'S',
        'ث' => 'S',
        'ج' => 'J',
        'ش' => 'X',
        'ح' => 'H',
        'ه' => 'H',
        'خ' => 'G',
        'غ' => 'G',
        'د' => 'D',
        'ض' => 'D',
        'ز' => 'Z',
        'ذ' => 'Z',
        'ظ' => 'Z',
        'ر' => 'R',
        'ف' => 'F',
        'ك' => 'K',
        'ق' => 'K',
        'ل' => 'L',
        'م' => 'M',
        'ن' => 'N',
        'و' => 'W',
        'ي' => 'Y',
    ];

    private const INTERNAL_SKIP = [
        'ا' => true,
        'و' => true,
        'ي' => true,
        'ء' => true,
    ];

    /**
     * Encode Arabic text into a deterministic uppercase ASCII phonetic key.
     */
    public static function encode(string $text, int $maxLength = 8, bool $perWord = true): string
    {
        if ($text === '' || $maxLength <= 0) {
            return '';
        }

        // Stage 1: Strip diacritics & tatweel, normalize orthography, strip non-Arabic.
        $cleaned = (string) preg_replace('/[\x{064B}-\x{065F}\x{0670}\x{0640}]/u', '', $text);
        $cleaned = strtr($cleaned, self::ORTHO_MAP);
        $cleaned = trim((string) preg_replace('/[^ءابتثجحخدذرزسشصضطظعغفقكلمنهوي\s]+/u', ' ', $cleaned));

        if ($cleaned === '') {
            return '';
        }

        $rawWords = preg_split('/\s+/u', $cleaned, -1, PREG_SPLIT_NO_EMPTY);
        if (!is_array($rawWords) || $rawWords === []) {
            return '';
        }

        // Stage 2: Merge compound prefixes and strip definite article 'ال'.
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

        // Stage 3 & 4: Phonetic mapping, compression, and truncation.
        if (!$perWord) {
            return self::encodeToken(implode('', $words), $maxLength);
        }

        $encoded = [];
        foreach ($words as $w) {
            $key = self::encodeToken($w, $maxLength);
            if ($key !== '') {
                $encoded[] = $key;
            }
        }

        return implode(' ', $encoded);
    }

    private static function encodeToken(string $token, int $maxLength): string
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
}
