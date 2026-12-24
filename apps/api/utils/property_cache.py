import json
import os
import threading
from contextlib import contextmanager
from typing import Optional

from config.state import state_path
from data.schemas import PropertyCollection

CACHE_DIR = state_path(".app_cache")
CACHE_FILE = CACHE_DIR / "properties.json"
PREV_CACHE_FILE = CACHE_DIR / "properties_prev.json"

# The catalogue is a file, and a file has no lock of its own. Two writers that
# read it at the same time read the same collection and write the same result
# back, and the listings of one of them are gone: the cache then holds fewer
# listings than the store does, and a reindex from the cache would publish the
# smaller one. The lock is held across the read AND the write - a lock around
# the write alone leaves the race exactly where it was.
#
# It is re-entrant, because the write itself takes it.
CACHE_LOCK = threading.RLock()


@contextmanager
def catalogue_write():
    """Hold the catalogue lock across a read-modify-write of the cache."""
    with CACHE_LOCK:
        yield


def save_collection(collection: PropertyCollection) -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    if CACHE_FILE.exists():
        try:
            PREV_CACHE_FILE.write_text(CACHE_FILE.read_text(encoding="utf-8"), encoding="utf-8")
        except Exception:
            pass
    data = collection.model_dump(mode="json")
    # The write is atomic. A reader that reads the file while it is written
    # must see the old catalogue or the new one - a half-written file does not
    # parse, and a reader that cannot parse it reads the catalogue as empty
    # and replaces it with what it holds.
    with CACHE_LOCK:
        temporary = CACHE_FILE.with_name(
            f"{CACHE_FILE.name}.{os.getpid()}.{threading.get_ident()}.tmp"
        )
        try:
            temporary.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            os.replace(temporary, CACHE_FILE)
        finally:
            if temporary.exists():
                try:
                    temporary.unlink()
                except OSError:
                    pass


def load_collection() -> Optional[PropertyCollection]:
    if not CACHE_FILE.exists():
        return None
    try:
        data = json.loads(CACHE_FILE.read_text(encoding="utf-8"))
        return PropertyCollection.model_validate(data)
    except Exception:
        return None


def load_previous_collection() -> Optional[PropertyCollection]:
    if not PREV_CACHE_FILE.exists():
        return None
    try:
        data = json.loads(PREV_CACHE_FILE.read_text(encoding="utf-8"))
        return PropertyCollection.model_validate(data)
    except Exception:
        return None


def clear_cache() -> None:
    try:
        CACHE_FILE.unlink()
    except Exception:
        pass
    try:
        PREV_CACHE_FILE.unlink()
    except Exception:
        pass
