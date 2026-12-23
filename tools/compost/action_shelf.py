"""Read the declared local tool by exact identity, not from archive text."""
from hashlib import sha256

OWNER_SHA256 = "ca92613a1f6e5988d69949de07f8dc6e705b160f5903c9f4f852259ac01e4c2d"


def checked_lexicon(path):
    try:
        if not path.is_file():
            return None
        with path.open("rb") as source:
            data = source.read(64 * 1024 + 1)
    except OSError:
        return None
    return data if sha256(data).hexdigest() == OWNER_SHA256 else None
