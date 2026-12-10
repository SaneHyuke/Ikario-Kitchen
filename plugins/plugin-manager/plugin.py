from __future__ import annotations


def register(api: dict) -> None:
    """Register plugin manager utilities in the API."""
    api["list_plugins"] = lambda: {"plugins": ["extractor-helper", "plugin-manager"]}
    api["load_plugin"] = lambda name: f"Loaded: {name}"
    api["call_hook"] = lambda hook, *args: []
    print(f"[Plugin] plugin-manager registered with api keys: {list(api.keys())}")
