-- =============================================================================
-- ArPhonex v0.2 — PostgreSQL Implementation (Pure PL/pgSQL, Zero Extensions)
-- =============================================================================
-- Marked IMMUTABLE + PARALLEL SAFE so it can be used directly in:
--   1. Generated columns:
--        name_phonex text GENERATED ALWAYS AS (arphonex_encode(full_name)) STORED
--   2. Expression B-Tree indexes:
--        CREATE INDEX idx_people_phonex ON people (arphonex_encode(full_name));
-- =============================================================================

CREATE OR REPLACE FUNCTION _arphonex_encode_token(
    token text,
    max_length int DEFAULT 8
)
RETURNS text
LANGUAGE sql
IMMUTABLE
STRICT
PARALLEL SAFE
AS $$
    SELECT CASE
        WHEN token = '' OR max_length <= 0 THEN ''
        ELSE left(
            regexp_replace(
                translate(
                    left(token, 1),
                    'اعءبتطسصثجشحهخغدضزذظرفكقلمنوي',
                    'AAABTTSSSJXHHGGDDZZZRFKKLMNWY'
                ) ||
                translate(
                    substr(token, 2),
                    'عبتطسصثجشحهخغدضزذظرفكقلمناويء',
                    'ABTTSSSJXHHGGDDZZZRFKKLMN'
                ),
                '(.)\1+',
                '\1',
                'g'
            ),
            max_length
        )
    END;
$$;

CREATE OR REPLACE FUNCTION arphonex_encode(
    input_text text,
    max_length int DEFAULT 8,
    per_word boolean DEFAULT true
)
RETURNS text
LANGUAGE plpgsql
IMMUTABLE
STRICT
PARALLEL SAFE
AS $$
DECLARE
    cleaned text;
    raw_words text[];
    merged_words text[] := ARRAY[]::text[];
    encoded_words text[] := ARRAY[]::text[];
    w text;
    canonical text;
    i int := 1;
    n int;
    key text;
BEGIN
    IF input_text = '' OR max_length <= 0 THEN
        RETURN '';
    END IF;

    -- Stage 1: Strip diacritics (U+064B..U+065F, U+0670) & Tatweel (U+0640),
    -- normalize orthography & Persian/Urdu variants, and strip non-Arabic chars.
    cleaned := regexp_replace(input_text, E'[\\u064B-\\u065F\\u0670\\u0640]', '', 'g');
    cleaned := translate(cleaned, 'أإآٱةہھىیؤئک', 'ااااهههييءءك');
    cleaned := btrim(
        regexp_replace(cleaned, '[^ءابتثجحخدذرزسشصضطظعغفقكلمنهوي[:space:]]+', ' ', 'g')
    );

    IF cleaned = '' THEN
        RETURN '';
    END IF;

    raw_words := regexp_split_to_array(cleaned, '[[:space:]]+');
    n := array_length(raw_words, 1);

    -- Stage 2: Merge compound prefixes and strip definite article 'ال'.
    WHILE i <= n LOOP
        w := raw_words[i];
        canonical := CASE w
            WHEN 'عبد' THEN 'عبد'
            WHEN 'ابو' THEN 'ابو'
            WHEN 'ابي' THEN 'ابو'
            WHEN 'ام'  THEN 'ام'
            WHEN 'ذو'  THEN 'ذو'
            WHEN 'ذي'  THEN 'ذو'
            ELSE NULL
        END;

        IF canonical IS NOT NULL AND i < n THEN
            w := canonical || raw_words[i + 1];
            i := i + 2;
        ELSE
            i := i + 1;
        END IF;

        IF char_length(w) > 3 AND left(w, 2) = 'ال' AND w <> 'الله' THEN
            w := substr(w, 3);
        END IF;

        merged_words := array_append(merged_words, w);
    END LOOP;

    -- Stage 3 & 4: Phonetic mapping, compression, and truncation.
    IF NOT per_word THEN
        RETURN _arphonex_encode_token(array_to_string(merged_words, ''), max_length);
    END IF;

    FOREACH w IN ARRAY merged_words LOOP
        key := _arphonex_encode_token(w, max_length);
        IF key <> '' THEN
            encoded_words := array_append(encoded_words, key);
        END IF;
    END LOOP;

    RETURN array_to_string(encoded_words, ' ');
END;
$$;
