"""Shared pytest fixtures for ai-project-init tests."""

from __future__ import annotations

import sys
from pathlib import Path

# Make the skill scripts importable as modules so tests can call render() directly.
SKILL_SCRIPTS = Path(__file__).resolve().parent.parent / "skills" / "ai-project-init" / "scripts"
if str(SKILL_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SKILL_SCRIPTS))
