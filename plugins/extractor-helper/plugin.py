from __future__ import annotations

from core.plugins import PluginMeta

def register(api: dict) -> None:
    """Register extractor helper functions in the API."""
    # Add extraction-related helper functions to the API
    api["extract_partition"] = lambda img, out: None  # placeholder
    api["detect_fs"] = lambda img: "unknown"  # placeholder
    api["list_images"] = lambda work_dir: []  # placeholder
    print(f"[Plugin] extractor-helper registered with api keys: {list(api.keys())}")
