using System;
using System.Collections.Generic;
using System.Text;

namespace ArPhonex
{
    /// <summary>
    /// ArPhonex v0.3 — Lightweight, deterministic, O(n) Arabic phonetic encoder for .NET.
    /// Zero external dependencies.
    /// </summary>
    public static class ArabicPhonex
    {
        public const string Version = "0.3.0";

        private static readonly Dictionary<char, char> OrthoMap = new()
        {
            ['أ'] = 'ا', ['إ'] = 'ا', ['آ'] = 'ا', ['ٱ'] = 'ا',
            ['ة'] = 'ه', ['ہ'] = 'ه', ['ھ'] = 'ه',
            ['ى'] = 'ي', ['ی'] = 'ي',
            ['ؤ'] = 'ء', ['ئ'] = 'ء',
            ['ک'] = 'ك',
        };

        private static readonly Dictionary<string, string> CompoundPrefixes = new()
        {
            ["عبد"] = "عبد",
            ["ابو"] = "ابو",
            ["ابي"] = "ابو",
            ["ام"] = "ام",
            ["ذو"] = "ذو",
            ["ذي"] = "ذو",
        };

        private static readonly Dictionary<char, char> PhoneticMap = new()
        {
            ['ا'] = 'A', ['ع'] = 'A', ['ء'] = 'A',
            ['ب'] = 'B', ['ت'] = 'T', ['ط'] = 'T',
            ['س'] = 'S', ['ص'] = 'S', ['ث'] = 'S',
            ['ج'] = 'J', ['ش'] = 'X',
            ['ح'] = 'H', ['ه'] = 'H',
            ['خ'] = 'G', ['غ'] = 'G',
            ['د'] = 'D', ['ض'] = 'D',
            ['ز'] = 'Z', ['ذ'] = 'Z', ['ظ'] = 'Z',
            ['ر'] = 'R', ['ف'] = 'F',
            ['ك'] = 'K', ['ق'] = 'K',
            ['ل'] = 'L', ['م'] = 'M', ['ن'] = 'N',
            ['و'] = 'W', ['ي'] = 'Y',
        };

        private static bool IsDiacriticOrTatweel(char c) =>
            (c >= '\u064B' && c <= '\u065F') || c == '\u0670' || c == '\u0640';

        private static bool IsInternalSkip(char c) =>
            c == 'ا' || c == 'و' || c == 'ي' || c == 'ء';

        private static string EncodeToken(string token, int maxLength)
        {
            if (string.IsNullOrEmpty(token) || maxLength <= 0)
                return string.Empty;

            if (!PhoneticMap.TryGetValue(token[0], out char firstCode))
                return string.Empty;

            if (maxLength == 1)
                return firstCode.ToString();

            var sb = new StringBuilder(maxLength);
            sb.Append(firstCode);
            char prev = firstCode;

            for (int i = 1; i < token.Length; i++)
            {
                char ch = token[i];
                if (IsInternalSkip(ch)) continue;
                if (!PhoneticMap.TryGetValue(ch, out char code) || code == prev) continue;
                sb.Append(code);
                if (sb.Length == maxLength) break;
                prev = code;
            }
            return sb.ToString();
        }

        public static string Encode(string? text, int maxLength = 8, bool perWord = true)
        {
            if (string.IsNullOrEmpty(text) || maxLength <= 0)
                return string.Empty;

            var cleaned = new StringBuilder(text.Length);
            foreach (char raw in text)
            {
                if (IsDiacriticOrTatweel(raw)) continue;
                char c = OrthoMap.TryGetValue(raw, out char mapped) ? mapped : raw;
                cleaned.Append(PhoneticMap.ContainsKey(c) ? c : ' ');
            }

            string[] rawWords = cleaned.ToString().Split(
                (char[]?)null, StringSplitOptions.RemoveEmptyEntries);
            if (rawWords.Length == 0)
                return string.Empty;

            var words = new List<string>(rawWords.Length);
            for (int i = 0; i < rawWords.Length;)
            {
                string w = rawWords[i];
                if (CompoundPrefixes.TryGetValue(w, out string? canonical) && i + 1 < rawWords.Length)
                {
                    w = canonical + rawWords[i + 1];
                    i += 2;
                }
                else
                {
                    i++;
                }

                if (w.Length > 3 && w.StartsWith("ال", StringComparison.Ordinal) && w != "الله")
                {
                    w = w.Substring(2);
                }
                words.Add(w);
            }

            if (!perWord)
                return EncodeToken(string.Concat(words), maxLength);

            var encoded = new List<string>(words.Count);
            foreach (string w in words)
            {
                string k = EncodeToken(w, maxLength);
                if (k.Length > 0) encoded.Add(k);
            }
            return string.Join(" ", encoded);
        }

        public static bool Match(string? a, string? b, int maxLength = 8, bool perWord = true)
        {
            string ka = Encode(a, maxLength, perWord);
            string kb = Encode(b, maxLength, perWord);
            return ka.Length > 0 && ka == kb;
        }
    }
}
