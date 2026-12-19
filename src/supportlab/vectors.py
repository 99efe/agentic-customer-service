"""Local embeddings and persistent cosine search. No messages are stored."""
from contextlib import closing
from hashlib import sha256
import json
import math
import sqlite3
from tempfile import NamedTemporaryFile
from pathlib import Path
from urllib.request import Request, urlopen

from .api import DATA

MODEL = "qwen3-embedding:0.6b"
DB = DATA / "policies.sqlite3"
DIM = 1024


def embed(texts):
    body = json.dumps({"model": MODEL, "input": texts, "truncate": False}).encode()
    req = Request("http://127.0.0.1:11435/api/embed", body, {"Content-Type": "application/json"})
    with urlopen(req, timeout=8) as response:
        vectors = json.load(response)["embeddings"]
    if len(vectors) != len(texts) or any(len(v) != DIM or not all(map(math.isfinite, v))
                                        or not any(v) for v in vectors):
        raise ValueError("Geçersiz embedding")
    return vectors


def connect(path, write=False):
    import sqlite_vec
    db = sqlite3.connect(path if write else path.as_uri()+"?mode=ro", uri=not write)
    try:
        db.enable_load_extension(True)
        sqlite_vec.load(db)
        db.enable_load_extension(False)
    except Exception:
        db.close()
        raise
    return db


def fingerprint(docs):
    return sha256(json.dumps([MODEL, DIM, docs], sort_keys=True).encode()).hexdigest()


def build(docs, path=DB):
    vectors = embed([d["title"]+"\n"+d["hint"]+"\n"+d["text"] for d in docs])
    with NamedTemporaryFile(dir=path.parent, delete=False) as f:
        temp = Path(f.name)
    try:
        with closing(connect(temp, write=True)) as db, db:
            db.execute(f"CREATE VIRTUAL TABLE policies USING vec0(id TEXT PRIMARY KEY, embedding float[{DIM}] distance_metric=cosine)")
            db.executemany("INSERT INTO policies VALUES (?,?)",
                           [(d["id"], json.dumps(v)) for d, v in zip(docs, vectors)])
            db.execute("CREATE TABLE metadata(model, fingerprint)")
            db.execute("INSERT INTO metadata VALUES (?,?)", (MODEL, fingerprint(docs)))
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def search(question, docs, path=DB):
    with closing(connect(path)) as db:
        if db.execute("SELECT * FROM metadata").fetchone() != (MODEL, fingerprint(docs)):
            raise ValueError("Belge dizini eski")
        query = embed(["Instruct: Given a customer question, retrieve the most relevant Turkish store support policy.\nQuery: " + question])[0]
        rows = db.execute("SELECT id, distance FROM policies WHERE embedding MATCH ? AND k=? ORDER BY distance",
                          (json.dumps(query), len(docs)))
        scores = {key: 1-distance for key, distance in rows}
        if set(scores) != {d["id"] for d in docs}:
            raise ValueError("Belge dizini eksik")
        return scores
