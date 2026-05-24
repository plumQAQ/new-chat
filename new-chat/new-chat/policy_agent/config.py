from __future__ import annotations

from pathlib import Path

import yaml

from policy_agent.models import AgentConfig


def load_config(path: str | Path) -> AgentConfig:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    return AgentConfig.model_validate(data)
