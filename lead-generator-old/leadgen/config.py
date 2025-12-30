import yaml
import os
from pathlib import Path
from typing import Any, Dict

DEFAULT_CONFIG_PATH = Path("config.yaml")

class Config:
    def __init__(self, path: Path = DEFAULT_CONFIG_PATH):
        self.config: Dict[str, Any] = {}
        self.load(path)

    def load(self, path: Path):
        if not path.exists():
             # Fallback or empty if not found, though ideally we warn
             print(f"Warning: Config file {path} not found. Using defaults.")
             return

        with open(path, "r", encoding="utf-8") as f:
            self.config = yaml.safe_load(f) or {}

    def get(self, key: str, default: Any = None) -> Any:
        # Support nested keys via "section.key"
        keys = key.split(".")
        val = self.config
        for k in keys:
            if isinstance(val, dict):
                val = val.get(k)
            else:
                return default
        return val if val is not None else default

# Global instance
cfg = Config()
