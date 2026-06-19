-- Trainingsdaten für die KI-Erkennung (Mensch vs. KI), zweisprachig (de/en).
-- Bewusst getrennt von `documents` (PAN-Plagiats-Import), das unangetastet bleibt.
CREATE TABLE IF NOT EXISTS samples (
    id         INT AUTO_INCREMENT PRIMARY KEY,
    label      ENUM('human','ai') NOT NULL,
    lang       ENUM('de','en')    NOT NULL,
    dataset    VARCHAR(50)        NOT NULL,   -- 'hc3'|'cheat'|'m4'|'pan_source'|'wikipedia'|'generated'
    content    MEDIUMTEXT         NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_label_lang (label, lang)
);
