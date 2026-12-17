"""The one place Taste talks to a live AI. Everything else in the app works without it.

`writer()` returns the Claude writer when an API key (or `ant auth login` profile) and the
`anthropic` SDK are available and TASTE_AI=live, otherwise a deterministic mock with the same
interface. Models are set in config (env): TASTE_AI_MODEL (default claude-sonnet-5-5) and
TASTE_AI_FAST_MODEL (default claude-haiku-5-5). The final production model may behave
differently from the transcripts in docs/ai/.
"""
from __future__ import annotations

import os
from pathlib import Path

PROMPT = (Path(__file__).parent / "prompts" / "curator.md").read_text()
MODEL = os.environ.get("TASTE_AI_MODEL", "claude-sonnet-5-5")
FAST_MODEL = os.environ.get("TASTE_AI_FAST_MODEL", "claude-haiku-5-5")


def build_input(sentences: list[str], held: list[str]) -> str:
    s = "\n".join(f"- {x}" for x in sentences[:6]) or "- (nothing yet)"
    h = ", ".join(held[:5]) or "(none)"
    return f"Sentences already shown to them:\n{s}\n\nThings that held their attention: {h}"


class MockWriter:
    name = "mock"

    def curator_note(self, sentences: list[str], held: list[str]) -> str:
        if not sentences:
            return "Nothing to say yet. Look around a little longer and the room will start to know you."
        first = sentences[0].rstrip(".").lower().replace("you like ", "").replace("you ", "")
        thing = f" {held[0]} is the clearest example." if held else ""
        return f"Most of what stopped you shares one quality: {first}.{thing} Everything else is still open."


class ClaudeWriter:
    def __init__(self) -> None:
        import anthropic  # optional dependency: pip install anthropic

        self.client = anthropic.Anthropic()
        self.name = FAST_MODEL

    def curator_note(self, sentences: list[str], held: list[str]) -> str:
        msg = self.client.messages.create(
            model=FAST_MODEL,
            max_tokens=400,
            system=PROMPT,
            output_config={"effort": "low"},
            messages=[{"role": "user", "content": build_input(sentences, held)}],
        )
        if msg.stop_reason == "refusal":
            return MockWriter().curator_note(sentences, held)
        return "".join(b.text for b in msg.content if b.type == "text").strip()


_w = None


def writer():
    global _w
    if _w is None:
        _w = MockWriter()
        if os.environ.get("TASTE_AI") == "live":
            try:
                _w = ClaudeWriter()
            except Exception:
                _w = MockWriter()
    return _w
