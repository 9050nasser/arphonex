/**
 * ArPhonex v0.2 — JavaScript Implementation (Zero Dependencies)
 * Works in both Browser (window.ArPhonex) and Node.js (module.exports).
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) {
    module.exports = factory();
  } else {
    root.ArPhonex = factory();
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  const DIACRITICS_TATWEEL_RE = /[\u064B-\u065F\u0670\u0640]/g;

  const ORTHO_MAP = {
    "أ": "ا",
    "إ": "ا",
    "آ": "ا",
    "ٱ": "ا",
    "ة": "ه",
    "ہ": "ه",
    "ھ": "ه",
    "ى": "ي",
    "ی": "ي",
    "ؤ": "ء",
    "ئ": "ء",
    "ک": "ك",
  };
  const ORTHO_RE = /[أإآٱةہھىیؤئک]/g;

  const NON_ARABIC_RE = /[^ءابتثجحخدذرزسشصضطظعغفقكلمنهوي\s]+/g;

  const COMPOUND_PREFIXES = {
    "عبد": "عبد",
    "ابو": "ابو",
    "ابي": "ابو",
    "ام": "ام",
    "ذو": "ذو",
    "ذي": "ذو",
  };

  const AL_EXCEPTIONS = new Set(["الله"]);

  const PHONETIC_MAP = {
    "ا": "A",
    "ع": "A",
    "ء": "A",
    "ب": "B",
    "ت": "T",
    "ط": "T",
    "س": "S",
    "ص": "S",
    "ث": "S",
    "ج": "J",
    "ش": "X",
    "ح": "H",
    "ه": "H",
    "خ": "G",
    "غ": "G",
    "د": "D",
    "ض": "D",
    "ز": "Z",
    "ذ": "Z",
    "ظ": "Z",
    "ر": "R",
    "ف": "F",
    "ك": "K",
    "ق": "K",
    "ل": "L",
    "م": "M",
    "ن": "N",
    "و": "W",
    "ي": "Y",
  };

  const INTERNAL_SKIP = new Set(["ا", "و", "ي", "ء"]);

  function mergeCompounds(words) {
    const merged = [];
    let i = 0;
    while (i < words.length) {
      const w = words[i];
      const canonical = COMPOUND_PREFIXES[w];
      if (canonical && i + 1 < words.length) {
        merged.push(canonical + words[i + 1]);
        i += 2;
      } else {
        merged.push(w);
        i += 1;
      }
    }
    return merged;
  }

  function stripDefiniteArticle(word) {
    if (word.length > 3 && word.startsWith("ال") && !AL_EXCEPTIONS.has(word)) {
      return word.slice(2);
    }
    return word;
  }

  function encodeToken(token, maxLength) {
    if (!token || maxLength <= 0) return "";
    const firstCode = PHONETIC_MAP[token[0]];
    if (!firstCode) return "";
    if (maxLength === 1) return firstCode;

    const out = [firstCode];
    let prev = firstCode;
    for (let i = 1; i < token.length; i++) {
      const ch = token[i];
      if (INTERNAL_SKIP.has(ch)) continue;
      const code = PHONETIC_MAP[ch];
      if (!code || code === prev) continue;
      out.push(code);
      if (out.length === maxLength) break;
      prev = code;
    }
    return out.join("");
  }

  function encode(text, maxLength = 8, perWord = true) {
    if (!text || maxLength <= 0) return "";

    const normalized = text
      .replace(DIACRITICS_TATWEEL_RE, "")
      .replace(ORTHO_RE, (ch) => ORTHO_MAP[ch]);

    const cleaned = normalized.replace(NON_ARABIC_RE, " ").trim();
    if (!cleaned) return "";

    const rawWords = cleaned.split(/\s+/);
    const processedWords = mergeCompounds(rawWords).map(stripDefiniteArticle);

    if (!perWord) {
      return encodeToken(processedWords.join(""), maxLength);
    }
    return processedWords
      .map((w) => encodeToken(w, maxLength))
      .filter(Boolean)
      .join(" ");
  }

  function explain(text, maxLength = 8, perWord = true) {
    if (!text || maxLength <= 0) {
      return {
        stage1: "",
        stage2: [],
        stage3: [],
        stage4: "",
      };
    }

    const normalized = text
      .replace(DIACRITICS_TATWEEL_RE, "")
      .replace(ORTHO_RE, (ch) => ORTHO_MAP[ch]);
    const cleaned = normalized.replace(NON_ARABIC_RE, " ").trim();
    if (!cleaned) {
      return { stage1: "", stage2: [], stage3: [], stage4: "" };
    }

    const rawWords = cleaned.split(/\s+/);
    const stage2 = mergeCompounds(rawWords).map(stripDefiniteArticle);

    const mapRaw = (w) =>
      Array.from(w)
        .map((ch, idx) => {
          if (idx >= 1 && INTERNAL_SKIP.has(ch)) return "·";
          return PHONETIC_MAP[ch] || "";
        })
        .join("");

    const stage3 = perWord
      ? stage2.map(mapRaw)
      : [mapRaw(stage2.join(""))];

    const stage4 = perWord
      ? stage2.map((w) => encodeToken(w, maxLength)).filter(Boolean).join(" ")
      : encodeToken(stage2.join(""), maxLength);

    return {
      stage1: rawWords.join(" "),
      stage2,
      stage3,
      stage4,
    };
  }

  function levenshtein(a, b) {
    const m = a.length;
    const n = b.length;
    if (m === 0) return n;
    if (n === 0) return m;
    const dp = new Array(n + 1);
    for (let j = 0; j <= n; j++) dp[j] = j;
    for (let i = 1; i <= m; i++) {
      let prev = dp[0];
      dp[0] = i;
      for (let j = 1; j <= n; j++) {
        const temp = dp[j];
        const cost = a[i - 1] === b[j - 1] ? 0 : 1;
        dp[j] = Math.min(dp[j] + 1, dp[j - 1] + 1, prev + cost);
        prev = temp;
      }
    }
    return dp[n];
  }

  return {
    version: "0.2.0",
    encode,
    explain,
    levenshtein,
  };
});
