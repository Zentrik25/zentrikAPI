from __future__ import annotations

import re
from pathlib import Path
from typing import ClassVar

_PROMPTS_DIR = Path(__file__).resolve().parent.parent.parent.parent / "prompts"

_VAR_PATTERN = re.compile(r"\{(\w+)\}")


class PromptTemplate:
    """A loaded template with known variable names for validation."""

    def __init__(self, name: str, source: str) -> None:
        self.name = name
        self.source = source
        self.variables: frozenset[str] = frozenset(_VAR_PATTERN.findall(source))

    def render(self, **kwargs: str) -> str:
        missing = self.variables - kwargs.keys()
        if missing:
            extras = kwargs.keys() - self.variables
            msg = f"Missing template variables for '{self.name}': {sorted(missing)}"
            if extras:
                msg += f" (extras: {sorted(extras)})"
            raise KeyError(msg)
        return self.source.format(**{k: v for k, v in kwargs.items() if k in self.variables})


class PromptLoader:
    """Loads and caches prompt templates from the `app/prompts/` directory.

    Templates are plain markdown files with ``{variable}`` placeholders.
    Each file name (sans ``.md``) is the template key: ``system``, ``rules``,
    ``fallback``, ``handoff``.

    Usage::

        loader = PromptLoader()
        system = loader.load("system")
        rendered = system.render(agent_name="AcmeBot", business_name="Acme", ...)
    """

    _instance: ClassVar[PromptLoader | None] = None
    _cache: dict[str, PromptTemplate]

    def __init__(self, prompts_dir: str | Path | None = None) -> None:
        self._dir = Path(prompts_dir) if prompts_dir else _PROMPTS_DIR
        self._cache = {}

    def load(self, name: str) -> PromptTemplate:
        if name not in self._cache:
            path = self._dir / f"{name}.md"
            if not path.is_file():
                raise FileNotFoundError(f"Prompt template not found: {path}")
            self._cache[name] = PromptTemplate(name, path.read_text(encoding="utf-8"))
        return self._cache[name]

    def preload_all(self) -> None:
        """Warm the cache by loading every .md file in the prompts directory."""
        for path in self._dir.glob("*.md"):
            self.load(path.stem)


_prompt_loader: PromptLoader | None = None


def get_prompt_loader() -> PromptLoader:
    global _prompt_loader
    if _prompt_loader is None:
        _prompt_loader = PromptLoader()
    return _prompt_loader
