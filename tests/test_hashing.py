import hashlib

from android_acquisition.hashing import sha256_file


def test_sha256_matches_hashlib(tmp_path):
    data = b"forensic test data\n" * 1000
    f = tmp_path / "sample.bin"
    f.write_bytes(data)
    assert sha256_file(f) == hashlib.sha256(data).hexdigest()


def test_sha256_empty_file(tmp_path):
    f = tmp_path / "empty.bin"
    f.write_bytes(b"")
    assert sha256_file(f) == hashlib.sha256(b"").hexdigest()
