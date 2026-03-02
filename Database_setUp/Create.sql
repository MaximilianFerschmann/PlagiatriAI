CREATE TABLE documents (
    id           INT AUTO_INCREMENT PRIMARY KEY,
    pan_id       VARCHAR(100),
    doc_type     ENUM('source','suspicious'),
    title        VARCHAR(255) NULL,
    language     VARCHAR(10) NULL,
    content      LONGTEXT,
    created_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
