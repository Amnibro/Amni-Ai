import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from adamsl.corpus import SECRET_BODY, SECRET_NAME, read_anthony_dirs, split_holdout


def test_secret_name_and_body_filters(tmp_path):
    good = tmp_path / "notes.md"
    good.write_text("Water is a compound of hydrogen and oxygen used by plants.", encoding="utf-8")
    secret_name = tmp_path / "hf_token.txt"
    secret_name.write_text("not actually a token but the filename looks secret", encoding="utf-8")
    secret_body = tmp_path / "config.txt"
    secret_body.write_text("aws key AKIAIOSFODNN7EXAMPLE should never be ingested", encoding="utf-8")
    docs, skipped = read_anthony_dirs([str(tmp_path)])
    paths = {p for p, _ in docs}
    assert str(good) in paths
    reasons = {s["path"]: s["reason"] for s in skipped}
    assert reasons[str(secret_name)] == "secret-like name"
    assert reasons[str(secret_body)] == "secret-like content"
    assert SECRET_NAME.search("id_rsa")
    assert SECRET_BODY.search("-----BEGIN RSA PRIVATE KEY-----")


def test_holdout_split_is_deterministic():
    assert split_holdout("Water") == split_holdout("Water")
    keys = [f"article-{i}" for i in range(200)]
    held = sum(1 for k in keys if split_holdout(k))
    assert 1 <= held <= 40
