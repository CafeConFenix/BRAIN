"""Desktop program settings, persisted through BRAIN's atomic data layer."""

from brain.core.data_manager import DataManager

DEFAULTS = {
    "background": False,
}


def read() -> dict:
    saved = DataManager().read("", "desktop")
    data = dict(DEFAULTS)
    if isinstance(saved, dict):
        for key in DEFAULTS:
            if isinstance(saved.get(key), bool):
                data[key] = saved[key]
    return data


def save(**changes) -> dict:
    data = read()
    for key, value in changes.items():
        if key in DEFAULTS:
            data[key] = bool(value)
    # Surface disk/permission errors instead of reporting a false success.
    DataManager().save("", "desktop", data)
    return data
