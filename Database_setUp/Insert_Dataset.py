
import mysql.connector
from pathlib import Path

conn = mysql.connector.connect(
    host="localhost",
    user="root",
    password="MyPass123!",
    database="plagiatriai"
)
cur = conn.cursor()

def insert_doc(pan_id, doc_type, text):
    sql = """
    INSERT INTO documents (pan_id, doc_type, content)
    VALUES (%s, %s, %s)
    """
    cur.execute(sql, (pan_id, doc_type, text))
for i in range(1,23):
    for path in Path("../../pan-plagiarism-corpus-2011/pan-plagiarism-corpus-2011/external-detection-corpus/source-document/part"+str(i)).glob("*.txt"):  #human written directory
        print(path)
        text = path.read_text(encoding="utf-8", errors="ignore")
        insert_doc(path.stem, "source", text)

for i in range(1,23):
    for path in Path("../../pan-plagiarism-corpus-2011/pan-plagiarism-corpus-2011/external-detection-corpus/suspicious-document/part"+str(i)).glob("*.txt"):  #suspicious directory
        print(path)
        text = path.read_text(encoding="utf-8", errors="ignore")
        insert_doc(path.stem, "source", text)

conn.commit()
cur.close()
conn.close()

