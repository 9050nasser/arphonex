/**
 * ArPhonex v0.3 — JavaScript Implementation (Zero Dependencies)
 * Supports Arabic & Cross-Script (Latin-to-Arabic), match(), similarity(), search().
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
  const NON_CROSS_RE = /[^ءابتثجحخدذرزسشصضطظعغفقكلمنهويa-zA-Z'\-\s]+/g;
  const ARABIC_CHAR_RE = /[ءابتثجحخدذرزسشصضطظعغفقكلمنهوي]/;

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

  // Cross-script (Latin transliterated Arabic) tables
  const LATIN_COMPOUND_PREFIXES = {
    abd: "abd",
    abdel: "abdl",
    abdal: "abdl",
    abdul: "abdl",
    abu: "abu",
    abo: "abu",
    abi: "abu",
    umm: "um",
    um: "um",
    om: "um",
  };
  const LATIN_ARTICLES = new Set(["al", "el", "ul"]);
  const LATIN_AL_EXCEPTIONS = new Set(["allah", "alaa", "ali"]);
  const LATIN_VOWELS = new Set(["a", "e", "i", "o", "u"]);
  const LATIN_DIGRAPHS = {
    kh: "G",
    gh: "G",
    sh: "X",
    ch: "X",
    th: "S",
    dh: "Z",
    ph: "F",
  };
  const LATIN_SINGLE = {
    b: "B",
    p: "B",
    t: "T",
    s: "S",
    j: "J",
    g: "J",
    h: "H",
    x: "X",
    d: "D",
    z: "Z",
    r: "R",
    f: "F",
    v: "F",
    k: "K",
    q: "K",
    c: "K",
    l: "L",
    m: "M",
    n: "N",
    w: "W",
    y: "Y",
  };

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

  function encodeArabicToken(token, maxLength) {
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

  function mergeLatinCompounds(words) {
    const merged = [];
    let i = 0;
    while (i < words.length) {
      const w = words[i];
      const canonical = LATIN_COMPOUND_PREFIXES[w];
      if (canonical && i + 1 < words.length) {
        const nxt = words[i + 1];
        if (canonical === "abd" && LATIN_ARTICLES.has(nxt) && i + 2 < words.length) {
          merged.push("abdl" + words[i + 2]);
          i += 3;
          continue;
        }
        merged.push(canonical + nxt);
        i += 2;
      } else if (LATIN_ARTICLES.has(w) && i + 1 < words.length) {
        merged.push(words[i + 1]);
        i += 2;
      } else {
        merged.push(w);
        i += 1;
      }
    }
    return merged;
  }

  function encodeLatinToken(token, maxLength) {
    let w = token.toLowerCase().replace(/[-']/g, "");
    if (!w || maxLength <= 0) return "";

    if (
      w.length > 4 &&
      (w.startsWith("al") || w.startsWith("el")) &&
      !LATIN_AL_EXCEPTIONS.has(w)
    ) {
      w = w.slice(2);
    }

    for (const pref of ["abdel", "abdul", "abdal"]) {
      if (w.startsWith(pref) && w.length > pref.length) {
        w = "abdl" + w.slice(pref.length);
        break;
      }
    }

    const out = [];
    let prev = "";
    let i = 0;
    const n = w.length;

    while (i < n && out.length < maxLength) {
      if (i + 1 < n) {
        const dg = w.slice(i, i + 2);
        const dgCode = LATIN_DIGRAPHS[dg];
        if (dgCode) {
          if (dgCode !== prev) {
            out.push(dgCode);
            prev = dgCode;
          }
          i += 2;
          continue;
        }
      }

      const ch = w[i];
      if (i === 0) {
        let code = "";
        if (LATIN_VOWELS.has(ch)) {
          code = "A";
        } else if (ch === "c" && i + 1 < n && "eiy".includes(w[i + 1])) {
          code = "S";
        } else {
          code = LATIN_SINGLE[ch] || "";
        }
        if (code) {
          out.push(code);
          prev = code;
        }
        i += 1;
        continue;
      }

      if (LATIN_VOWELS.has(ch) || ch === "w" || ch === "y") {
        i += 1;
        continue;
      }

      let code = "";
      if (ch === "c" && i + 1 < n && "eiy".includes(w[i + 1])) {
        code = "S";
      } else {
        code = LATIN_SINGLE[ch] || "";
      }
      if (code && code !== prev) {
        out.push(code);
        prev = code;
      }
      i += 1;
    }
    return out.join("");
  }

  function encode(text, maxLength = 8, perWord = true, crossScript = false) {
    if (!text || maxLength <= 0) return "";

    const normalized = text
      .replace(DIACRITICS_TATWEEL_RE, "")
      .replace(ORTHO_RE, (ch) => ORTHO_MAP[ch]);

    if (!crossScript) {
      const cleaned = normalized.replace(NON_ARABIC_RE, " ").trim();
      if (!cleaned) return "";
      const rawWords = cleaned.split(/\s+/);
      const processedWords = mergeCompounds(rawWords).map(stripDefiniteArticle);
      if (!perWord) {
        return encodeArabicToken(processedWords.join(""), maxLength);
      }
      return processedWords
        .map((w) => encodeArabicToken(w, maxLength))
        .filter(Boolean)
        .join(" ");
    }

    const cleaned = normalized.replace(NON_CROSS_RE, " ").trim();
    if (!cleaned) return "";
    const rawTokens = cleaned.split(/\s+/);
    const keys = [];
    let i = 0;
    while (i < rawTokens.length) {
      if (ARABIC_CHAR_RE.test(rawTokens[i])) {
        const arRun = [];
        while (i < rawTokens.length && ARABIC_CHAR_RE.test(rawTokens[i])) {
          const arOnly = rawTokens[i].replace(NON_ARABIC_RE, "");
          if (arOnly) arRun.push(arOnly);
          i += 1;
        }
        for (const w of mergeCompounds(arRun).map(stripDefiniteArticle)) {
          const k = encodeArabicToken(w, maxLength);
          if (k) keys.push(k);
        }
      } else {
        const latRun = [];
        while (i < rawTokens.length && !ARABIC_CHAR_RE.test(rawTokens[i])) {
          const latClean = rawTokens[i].toLowerCase().replace(/^[-']+|[-']+$/g, "");
          if (latClean) latRun.push(latClean);
          i += 1;
        }
        for (const w of mergeLatinCompounds(latRun)) {
          const k = encodeLatinToken(w, maxLength);
          if (k) keys.push(k);
        }
      }
    }

    if (!perWord) {
      const joined = keys.join("");
      if (!joined) return "";
      let out = joined[0];
      for (let j = 1; j < joined.length && out.length < maxLength; j++) {
        if (joined[j] !== out[out.length - 1]) out += joined[j];
      }
      return out;
    }
    return keys.join(" ");
  }

  function explain(text, maxLength = 8, perWord = true, crossScript = false) {
    if (!text || maxLength <= 0) {
      return { stage1: "", stage2: [], stage3: [], stage4: "" };
    }
    if (crossScript) {
      const normalized = text
        .replace(DIACRITICS_TATWEEL_RE, "")
        .replace(ORTHO_RE, (ch) => ORTHO_MAP[ch])
        .replace(NON_CROSS_RE, " ")
        .trim();
      const stage4 = encode(text, maxLength, perWord, true);
      return {
        stage1: normalized,
        stage2: normalized ? normalized.split(/\s+/) : [],
        stage3: stage4 ? stage4.split(" ") : [],
        stage4,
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

    const stage3 = perWord ? stage2.map(mapRaw) : [mapRaw(stage2.join(""))];
    const stage4 = perWord
      ? stage2.map((w) => encodeArabicToken(w, maxLength)).filter(Boolean).join(" ")
      : encodeArabicToken(stage2.join(""), maxLength);

    return { stage1: rawWords.join(" "), stage2, stage3, stage4 };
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

  function match(a, b, maxLength = 8, perWord = true, crossScript = false) {
    const ka = encode(a, maxLength, perWord, crossScript);
    const kb = encode(b, maxLength, perWord, crossScript);
    return Boolean(ka) && ka === kb;
  }

  function similarity(a, b, maxLength = 8, perWord = true, crossScript = false) {
    const sa = String(a || "").trim();
    const sb = String(b || "").trim();
    if (!sa || !sb) return 0;
    if (sa === sb) return 1;
    const ka = encode(sa, maxLength, perWord, crossScript);
    const kb = encode(sb, maxLength, perWord, crossScript);
    if (!ka || !kb) return 0;
    const rawSim = 1 - levenshtein(sa, sb) / Math.max(sa.length, sb.length);
    if (ka === kb) {
      return Number((0.7 + 0.3 * rawSim).toFixed(4));
    }
    const keySim = 1 - levenshtein(ka, kb) / Math.max(ka.length, kb.length);
    return Number((0.65 * keySim).toFixed(4));
  }

  function search(query, candidates, topK = 5, maxLength = 8, crossScript = false) {
    const qKey = encode(query, maxLength, true, crossScript);
    if (!qKey || topK <= 0) return [];
    const qTokens = qKey.split(" ");
    const matched = [];
    for (const cand of candidates) {
      const cKey = encode(cand, maxLength, true, crossScript);
      if (!cKey) continue;
      const cTokens = cKey.split(" ");
      if (qTokens.every((qt) => cTokens.some((ct) => ct.startsWith(qt)))) {
        matched.push({
          name: cand,
          key: cKey,
          score: similarity(query, cand, maxLength, true, crossScript),
        });
      }
    }
    matched.sort((x, y) => y.score - x.score);
    return matched.slice(0, topK);
  }

  return {
    version: "0.3.0",
    encode,
    explain,
    levenshtein,
    match,
    similarity,
    search,
  };
});
