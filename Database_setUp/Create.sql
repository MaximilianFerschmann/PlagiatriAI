CREATE TABLE documents (
    id           INT AUTO_INCREMENT PRIMARY KEY,
    pan_id       VARCHAR(100),
    doc_type     ENUM('source','suspicious'),
    content      LONGTEXT,
    created_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
