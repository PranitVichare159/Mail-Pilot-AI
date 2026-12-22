import json
import os
import tempfile
import threading
from pathlib import Path
from typing import Any


DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

_LOCKS: dict[str, threading.RLock] = {}
_LOCKS_GUARD = threading.Lock()


def _get_lock(path: Path) -> threading.RLock:
    key = str(path.resolve())
    with _LOCKS_GUARD:
        return _LOCKS.setdefault(key, threading.RLock())


def initialize_json_file(filename: str, default: Any) -> Path:
    path = DATA_DIR / filename
    lock = _get_lock(path)
    with lock:
        if not path.exists():
            path.write_text(
                json.dumps(default, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
    return path


def read_json(filename: str, default: Any) -> Any:
    path = initialize_json_file(filename, default)
    lock = _get_lock(path)
    with lock:
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise RuntimeError(f"{filename} contains invalid JSON") from exc


def write_json(filename: str, data: Any) -> None:
    path = initialize_json_file(filename, [] if isinstance(data, list) else {})
    lock = _get_lock(path)
    with lock:
        fd, temp_name = tempfile.mkstemp(
            prefix=f".{filename}.",
            suffix=".tmp",
            dir=str(DATA_DIR),
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as temp_file:
                json.dump(data, temp_file, ensure_ascii=False, indent=2)
                temp_file.flush()
                os.fsync(temp_file.fileno())
            os.replace(temp_name, path)
        except Exception:
            if os.path.exists(temp_name):
                os.unlink(temp_name)
            raise


def update_json(filename: str, default: Any, updater):
    path = initialize_json_file(filename, default)
    lock = _get_lock(path)
    with lock:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise RuntimeError(f"{filename} contains invalid JSON") from exc
        updated = updater(data)
        fd, temp_name = tempfile.mkstemp(prefix=f".{filename}.", suffix=".tmp", dir=str(DATA_DIR))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as temp_file:
                json.dump(updated, temp_file, ensure_ascii=False, indent=2)
                temp_file.flush()
                os.fsync(temp_file.fileno())
            os.replace(temp_name, path)
        except Exception:
            if os.path.exists(temp_name):
                os.unlink(temp_name)
            raise
        return updated
