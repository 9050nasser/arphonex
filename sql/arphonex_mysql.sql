-- =============================================================================
-- ArPhonex v0.3 — MySQL 8.0+ / MariaDB 10.6+ Implementation
-- =============================================================================
-- Deterministic stored function suitable for GENERATED STORED columns & B-Tree:
--   ALTER TABLE citizens
--     ADD COLUMN name_phonex VARCHAR(64)
--     GENERATED ALWAYS AS (arphonex_encode(full_name, 8, TRUE)) STORED,
--     ADD INDEX idx_citizens_phonex (name_phonex);
-- =============================================================================

DELIMITER $$

DROP FUNCTION IF EXISTS _arphonex_encode_token$$
CREATE FUNCTION _arphonex_encode_token(token VARCHAR(255), max_length INT)
RETURNS VARCHAR(64)
DETERMINISTIC
NO SQL
BEGIN
    DECLARE i INT DEFAULT 2;
    DECLARE n INT;
    DECLARE ch VARCHAR(4);
    DECLARE code CHAR(1);
    DECLARE prev_code CHAR(1);
    DECLARE result VARCHAR(64) DEFAULT '';

    IF token IS NULL OR token = '' OR max_length <= 0 THEN
        RETURN '';
    END IF;

    SET n = CHAR_LENGTH(token);
    SET ch = SUBSTRING(token, 1, 1);
    SET prev_code = CASE ch
        WHEN 'ا' THEN 'A' WHEN 'ع' THEN 'A' WHEN 'ء' THEN 'A'
        WHEN 'ب' THEN 'B' WHEN 'ت' THEN 'T' WHEN 'ط' THEN 'T'
        WHEN 'س' THEN 'S' WHEN 'ص' THEN 'S' WHEN 'ث' THEN 'S'
        WHEN 'ج' THEN 'J' WHEN 'ش' THEN 'X'
        WHEN 'ح' THEN 'H' WHEN 'ه' THEN 'H'
        WHEN 'خ' THEN 'G' WHEN 'غ' THEN 'G'
        WHEN 'د' THEN 'D' WHEN 'ض' THEN 'D'
        WHEN 'ز' THEN 'Z' WHEN 'ذ' THEN 'Z' WHEN 'ظ' THEN 'Z'
        WHEN 'ر' THEN 'R' WHEN 'ف' THEN 'F'
        WHEN 'ك' THEN 'K' WHEN 'ق' THEN 'K'
        WHEN 'ل' THEN 'L' WHEN 'م' THEN 'M' WHEN 'ن' THEN 'N'
        WHEN 'و' THEN 'W' WHEN 'ي' THEN 'Y'
        ELSE ''
    END;

    IF prev_code = '' THEN
        RETURN '';
    END IF;

    SET result = prev_code;
    IF max_length = 1 THEN
        RETURN result;
    END IF;

    WHILE i <= n AND CHAR_LENGTH(result) < max_length DO
        SET ch = SUBSTRING(token, i, 1);
        IF ch NOT IN ('ا', 'و', 'ي', 'ء') THEN
            SET code = CASE ch
                WHEN 'ع' THEN 'A' WHEN 'ب' THEN 'B'
                WHEN 'ت' THEN 'T' WHEN 'ط' THEN 'T'
                WHEN 'س' THEN 'S' WHEN 'ص' THEN 'S' WHEN 'ث' THEN 'S'
                WHEN 'ج' THEN 'J' WHEN 'ش' THEN 'X'
                WHEN 'ح' THEN 'H' WHEN 'ه' THEN 'H'
                WHEN 'خ' THEN 'G' WHEN 'غ' THEN 'G'
                WHEN 'د' THEN 'D' WHEN 'ض' THEN 'D'
                WHEN 'ز' THEN 'Z' WHEN 'ذ' THEN 'Z' WHEN 'ظ' THEN 'Z'
                WHEN 'ر' THEN 'R' WHEN 'ف' THEN 'F'
                WHEN 'ك' THEN 'K' WHEN 'ق' THEN 'K'
                WHEN 'ل' THEN 'L' WHEN 'م' THEN 'M' WHEN 'ن' THEN 'N'
                ELSE ''
            END;
            IF code <> '' AND code <> prev_code THEN
                SET result = CONCAT(result, code);
                SET prev_code = code;
            END IF;
        END IF;
        SET i = i + 1;
    END WHILE;

    RETURN result;
END$$

DROP FUNCTION IF EXISTS arphonex_encode$$
CREATE FUNCTION arphonex_encode(input_text TEXT, max_length INT, per_word BOOLEAN)
RETURNS VARCHAR(255)
DETERMINISTIC
NO SQL
BEGIN
    DECLARE cleaned TEXT;
    DECLARE word VARCHAR(255);
    DECLARE next_word VARCHAR(255);
    DECLARE canonical VARCHAR(16);
    DECLARE pos INT;
    DECLARE next_pos INT;
    DECLARE merged_all TEXT DEFAULT '';
    DECLARE out_str VARCHAR(255) DEFAULT '';
    DECLARE tok_key VARCHAR(64);

    IF input_text IS NULL OR input_text = '' OR max_length <= 0 THEN
        RETURN '';
    END IF;

    -- Stage 1: Strip diacritics & tatweel, normalize orthography, strip non-Arabic
    SET cleaned = REGEXP_REPLACE(input_text, '[\\x{064B}-\\x{065F}\\x{0670}\\x{0640}]', '');
    SET cleaned = REPLACE(REPLACE(REPLACE(REPLACE(cleaned, 'أ', 'ا'), 'إ', 'ا'), 'آ', 'ا'), 'ٱ', 'ا');
    SET cleaned = REPLACE(REPLACE(REPLACE(cleaned, 'ة', 'ه'), 'ہ', 'ه'), 'ھ', 'ه');
    SET cleaned = REPLACE(REPLACE(cleaned, 'ى', 'ي'), 'ی', 'ي');
    SET cleaned = REPLACE(REPLACE(cleaned, 'ؤ', 'ء'), 'ئ', 'ء');
    SET cleaned = REPLACE(cleaned, 'ک', 'ك');
    SET cleaned = TRIM(REGEXP_REPLACE(cleaned, '[^ءابتثجحخدذرزسشصضطظعغفقكلمنهوي[:space:]]+', ' '));
    SET cleaned = REGEXP_REPLACE(cleaned, '[[:space:]]+', ' ');

    IF cleaned = '' THEN
        RETURN '';
    END IF;

    -- Stage 2, 3 & 4: Iterate words, merge compound prefixes, strip 'ال', encode
    WHILE cleaned <> '' DO
        SET pos = LOCATE(' ', cleaned);
        IF pos = 0 THEN
            SET word = cleaned;
            SET cleaned = '';
        ELSE
            SET word = SUBSTRING(cleaned, 1, pos - 1);
            SET cleaned = SUBSTRING(cleaned, pos + 1);
        END IF;

        SET canonical = CASE word
            WHEN 'عبد' THEN 'عبد'
            WHEN 'ابو' THEN 'ابو'
            WHEN 'ابي' THEN 'ابو'
            WHEN 'ام'  THEN 'ام'
            WHEN 'ذو'  THEN 'ذو'
            WHEN 'ذي'  THEN 'ذو'
            ELSE NULL
        END;

        IF canonical IS NOT NULL AND cleaned <> '' THEN
            SET next_pos = LOCATE(' ', cleaned);
            IF next_pos = 0 THEN
                SET next_word = cleaned;
                SET cleaned = '';
            ELSE
                SET next_word = SUBSTRING(cleaned, 1, next_pos - 1);
                SET cleaned = SUBSTRING(cleaned, next_pos + 1);
            END IF;
            SET word = CONCAT(canonical, next_word);
        END IF;

        IF CHAR_LENGTH(word) > 3 AND LEFT(word, 2) = 'ال' AND word <> 'الله' THEN
            SET word = SUBSTRING(word, 3);
        END IF;

        IF per_word THEN
            SET tok_key = _arphonex_encode_token(word, max_length);
            IF tok_key <> '' THEN
                SET out_str = IF(out_str = '', tok_key, CONCAT(out_str, ' ', tok_key));
            END IF;
        ELSE
            SET merged_all = CONCAT(merged_all, word);
        END IF;
    END WHILE;

    IF NOT per_word THEN
        RETURN _arphonex_encode_token(merged_all, max_length);
    END IF;

    RETURN out_str;
END$$

DELIMITER ;
