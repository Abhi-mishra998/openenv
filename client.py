"""
DBRE Environment Client  (Production-grade)
============================================

Wraps openenv's EnvClient with DBRE-specific action/observation types.

Wire format expected from the server:
{
    "observation": {
        "logs":                 [...],
        "last_action_feedback": "...",
    },
    "reward":   float,
    "done":     bool,
    "metadata": { ... }    ← top-level (added by app.py's serialization patch)
}
"""

from typing import Any, Dict, Optional

from openenv.core import EnvClient
from openenv.core.client_types import StepResult
from openenv.core.env_server.types import State

try:
    from .models import DbreAction, DbreObservation
except ImportError:
    from models import DbreAction, DbreObservation


class DbreEnv(EnvClient[DbreAction, DbreObservation, State]):
    """
    Production-grade DBRE Environment Client.

    Key responsibilities:
      • Build the correct JSON payload for /step.
      • Read metadata from the top-level 'metadata' key.
    """

    # ------------------------------------------------------------------
    # REQUEST PAYLOAD
    # ------------------------------------------------------------------
    def _step_payload(self, action: DbreAction) -> Dict[str, Any]:
        payload = {"message": action.message}
        if action.reasoning is not None:
            payload["reasoning"] = action.reasoning
        return payload

    # ------------------------------------------------------------------
    # RESPONSE PARSING
    # ------------------------------------------------------------------
    def _parse_result(self, payload: Dict) -> StepResult[DbreObservation]:
        """
        Convert the server wire response to a typed StepResult.
        Supports both wrapped REST responses and flat WebSocket responses.
        """
        # REST sends {"observation": {...}, "reward": X, "done": Y}
        # WebSockets (via openenv) sends flat observation directly
        
        if "observation" in payload:
            obs_data = payload["observation"] or {}
            reward = float(payload.get("reward", 0.0))
            done = bool(payload.get("done", False))
        else:
            # Assume flat response
            obs_data = payload
            reward = float(payload.get("reward", 0.0))
            done = bool(payload.get("done", False))

        # Metadata lives at the top level or inside the observation
        metadata: Dict[str, Any] = payload.get("metadata") or obs_data.get("metadata") or {}

        observation = DbreObservation(
            logs=obs_data.get("logs") or [],
            last_action_feedback=obs_data.get("last_action_feedback") or "",
            hint=obs_data.get("hint") or "",
            result_type=obs_data.get("result_type"),
            metadata=metadata,
            done=done,
            reward=reward,
        )

        return StepResult(
            observation=observation,
            reward=reward,
            done=done,
        )

    # ------------------------------------------------------------------
    # STATE PARSING
    # ------------------------------------------------------------------
    def _parse_state(self, payload: Dict) -> State:
        return State(
            episode_id=payload.get("episode_id"),
            step_count=payload.get("step_count", 0),
        )