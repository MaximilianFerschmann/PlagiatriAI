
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

for i in range(1,24):
    for path in Path("../../pan-plagiarism-corpus-2011/pan-plagiarism-corpus-2011/external-detection-corpus/source-document/part"+str(i)).glob("*.txt"):  #human written directory
        text = path.read_text(encoding="utf-8", errors="ignore")
        insert_doc(path.stem, "source", text)
    print("Source Part1: "+ str(i) + "/23")
    for path in Path("../../pan-plagiarism-corpus-2011_part2/pan-plagiarism-corpus-2011/external-detection-corpus/source-document/part" + str(
                    i)).glob("*.txt"):  # human written directory
        text = path.read_text(encoding="utf-8", errors="ignore")
        insert_doc(path.stem, "source", text)
    print("Source Part2: " + str(i) + "/23")

for i in range(1,24):
    for path in Path("../../pan-plagiarism-corpus-2011/pan-plagiarism-corpus-2011/external-detection-corpus/suspicious-document/part"+str(i)).glob("*.txt"):  #suspicious directory
        text = path.read_text(encoding="utf-8", errors="ignore")
        insert_doc(path.stem, "suspicious", text)
    print("Sus Part1: " + str(i) + "/23")
    for path in Path("../../pan-plagiarism-corpus-2011_part2/pan-plagiarism-corpus-2011/external-detection-corpus/suspicious-document/part"+str(i)).glob("*.txt"):  #suspicious directory
        text = path.read_text(encoding="utf-8", errors="ignore")
        insert_doc(path.stem, "suspicious", text)
    print("Sus Part2: " + str(i) + "/23")

for i in range(1,11):
    for path in Path("../../pan-plagiarism-corpus-2011/pan-plagiarism-corpus-2011/intrinsic-detection-corpus/suspicious-document/part"+str(i)).glob("*.txt"):  #suspicious directory
        text = path.read_text(encoding="utf-8", errors="ignore")
        insert_doc(path.stem, "suspicious", text)
    print("Sus intrinsic Part1: " + str(i) + "/10")
    for path in Path("../../pan-plagiarism-corpus-2011_part2/pan-plagiarism-corpus-2011/intrinsic-detection-corpus/suspicious-document/part"+str(i)).glob("*.txt"):  #suspicious directory
        text = path.read_text(encoding="utf-8", errors="ignore")
        insert_doc(path.stem, "suspicious", text)
    print("Sus intrinsic Part2: " + str(i) + "/10")

conn.commit()
cur.close()
conn.close()

