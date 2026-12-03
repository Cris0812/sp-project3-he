from common.io_utils import read_blobs, write_blobs


def test_write_read_blobs_round_trip(tmp_path):
    path = tmp_path / "blobs.bin"
    expected = [b"", b"abc", bytes(range(256))]

    write_blobs(path, expected)

    assert read_blobs(path) == expected
