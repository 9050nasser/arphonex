<?php

declare(strict_types=1);

require_once __DIR__ . '/ArPhonex.php';

use ArPhonex\ArPhonex;

$vectorsPath = dirname(__DIR__) . '/test_vectors.json';
$vectors = json_decode((string) file_get_contents($vectorsPath), true, 512, JSON_THROW_ON_ERROR);

$count = 0;

foreach ($vectors['equivalent_pairs'] as $c) {
    foreach (['a', 'b'] as $side) {
        $actual = ArPhonex::encode($c[$side]);
        if ($actual !== $c['expected']) {
            fwrite(STDERR, "FAIL equiv_{$side}: {$c[$side]} -> got '{$actual}', expected '{$c['expected']}'\n");
            exit(1);
        }
        $count++;
    }
}

foreach ($vectors['negative_pairs'] as $c) {
    $ra = ArPhonex::encode($c['a']);
    $rb = ArPhonex::encode($c['b']);
    if ($ra !== $c['expected_a'] || $rb !== $c['expected_b'] || $ra === $rb) {
        fwrite(STDERR, "FAIL negative: {$c['a']} ({$ra}) vs {$c['b']} ({$rb})\n");
        exit(1);
    }
    $count += 2;
}

foreach ($vectors['single_cases'] as $c) {
    $actual = ArPhonex::encode($c['input'], (int) $c['max_length'], (bool) $c['per_word']);
    if ($actual !== $c['expected']) {
        fwrite(STDERR, "FAIL single: '{$c['input']}' -> got '{$actual}', expected '{$c['expected']}'\n");
        exit(1);
    }
    $count++;
}

echo "[OK] PHP passed 100% of Golden Test Suite ({$count} assertions)\n";
