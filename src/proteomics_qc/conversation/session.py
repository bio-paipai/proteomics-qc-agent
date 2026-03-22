from __future__ import annotations

import json
from pathlib import Path

from .models import ConversationState


SESSION_DIRNAME = ".pqc_session"
SESSION_FILENAME = "session.json"


def conversation_session_path(output_dir: str | Path) -> Path:
    return Path(output_dir) / SESSION_DIRNAME / SESSION_FILENAME


def load_conversation_state(output_dir: str | Path) -> ConversationState:
    session_path = conversation_session_path(output_dir)
    if not session_path.exists():
        return ConversationState(output_dir=str(Path(output_dir)), session_path=str(session_path))
    with session_path.open("r", encoding="utf-8") as handle:
        payload = json.load(handle)
    state = ConversationState.from_dict(payload)
    state.output_dir = str(Path(output_dir))
    state.session_path = str(session_path)
    return state


def save_conversation_state(state: ConversationState) -> ConversationState:
    session_path = conversation_session_path(state.output_dir)
    session_path.parent.mkdir(parents=True, exist_ok=True)
    state.session_path = str(session_path)
    with session_path.open("w", encoding="utf-8") as handle:
        json.dump(state.to_dict(), handle, ensure_ascii=False, indent=2)
    return state
