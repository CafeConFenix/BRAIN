"""Desktop program settings, persisted through BRAIN's atomic data layer."""

from brain.core.data_manager import DataManager

DEFAULTS = {
    "background": False,
}


def read() -> dict:
    manager = DataManager()
    saved = manager.read("", "desktop")
    data = dict(DEFAULTS)
    if isinstance(saved, dict):
        for key in DEFAULTS:
            if isinstance(saved.get(key), bool):
                data[key] = saved[key]
    return data


def save(**changes) -> dict:
    manager = DataManager()
    with manager.lock("desktop"):
        saved = manager.read("", "desktop")
        data = dict(DEFAULTS)
        if isinstance(saved, dict):
            for key in DEFAULTS:
                if isinstance(saved.get(key), bool):
                    data[key] = saved[key]
        for key, value in changes.items():
            if key in DEFAULTS:
                data[key] = bool(value)
        # Surface disk/permission errors instead of reporting a false success.
        manager.save("", "desktop", data)
    return data
