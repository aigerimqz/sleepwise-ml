import sqlite3

from batch import predict_batch


def test_batch_run(tmp_path, monkeypatch):
    path = tmp_path / "test.db"
    monkeypatch.setattr(predict_batch, "DB", str(path))
    predict_batch.run()
    predict_batch.run()
    db = sqlite3.connect(path)
    ids = [row[0] for row in db.execute("SELECT id FROM predictions ORDER BY id")]
    levels = {row[0] for row in db.execute("SELECT short_sleep FROM predictions")}
    db.close()
    assert ids == list(range(1, 101))
    assert levels <= {"low", "medium", "high"}
