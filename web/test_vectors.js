/**
 * Node.js Golden Test Suite runner for web/arphonex.js.
 */
"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { encode } = require("./arphonex.js");

const vectorsPath = path.join(__dirname, "..", "test_vectors.json");
const vectors = JSON.parse(fs.readFileSync(vectorsPath, "utf8"));

let count = 0;

for (const c of vectors.equivalent_pairs) {
  assert.equal(encode(c.a), c.expected, `equiv_a failed: ${c.a}`);
  assert.equal(encode(c.b), c.expected, `equiv_b failed: ${c.b}`);
  count += 2;
}

for (const c of vectors.negative_pairs) {
  const ra = encode(c.a);
  const rb = encode(c.b);
  assert.equal(ra, c.expected_a, `neg_a failed: ${c.a}`);
  assert.equal(rb, c.expected_b, `neg_b failed: ${c.b}`);
  assert.notEqual(ra, rb, `negative collision: ${c.a} vs ${c.b}`);
  count += 2;
}

for (const c of vectors.single_cases) {
  assert.equal(
    encode(c.input, c.max_length, c.per_word),
    c.expected,
    `single failed: ${JSON.stringify(c.input)}`
  );
  count += 1;
}

console.log(`[OK] JS passed 100% of Golden Test Suite (${count} assertions)`);
