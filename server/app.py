"""
FastAPI application for the DBRE Env Environment.
==================================================

HTTP endpoints
──────────────
  POST /reset      Reset the environment → initial observation
  POST /step       Execute an action     → step observation
  GET  /state      Current environment state
  GET  /schema     Action / observation schemas
  GET  /metadata   API metadata and documentation
  GET  /           Root → redirects to /metadata
  WS   /ws         WebSocket endpoint for persistent (stateful) sessions
"""
import os
import sys
from datetime import datetime, timezone
from typing import Dict, Any, Optional
import typing
import logging

logger = logging.getLogger("dbre_app")

# ── Path setup ────────────────────────────────────────────────────────────────
_current_dir = os.path.dirname(os.path.abspath(__file__))
_parent_dir  = os.path.dirname(_current_dir)
for _p in (_parent_dir, _current_dir):
    if _p not in sys.path:
        sys.path.insert(0, _p)

# ── openenv import ────────────────────────────────────────────────────────────
try:
    import openenv.core.env_server
    from openenv.core.env_server.http_server import create_app
except Exception as exc:
    raise ImportError(
        "openenv is required. Install dependencies with:\n    uv sync\n"
    ) from exc

# ── Project imports ───────────────────────────────────────────────────────────
try:
    from models import DbreAction, DbreObservation
    from server.environment import DbreEnvironment
except ImportError:
    try:
        from ..models import DbreAction, DbreObservation
        from .environment import DbreEnvironment
    except (ImportError, ValueError):
        from models import DbreAction, DbreObservation
        from environment import DbreEnvironment

from openenv.core.env_server import serialization as _openenv_serialization
from openenv.core.env_server import http_server as _openenv_http_server
from pydantic import ConfigDict
from openenv.core.env_server.types import State
from pydantic.fields import FieldInfo
from fastapi import Request, HTTPException, Body
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.encoders import jsonable_encoder
import openenv.core.env_server.http_server as _upstream_http
import openenv.core.env_server.types as _upstream_types


def get_result_type(action_name: str) -> str:
    """Consistently map actions to diagnostic/remediation labels."""
    if action_name in ["inspect_logs", "analyze_query", "check_locks"]:
        return "diagnostic"
    elif action_name in ["add_index", "kill_query", "optimize_query"]:
        return "remediation"
    elif action_name == "verify_recovery":
        return "diagnostic"
    return "diagnostic"

def _patched_serialize_observation(data: Any, _action_name: Optional[str] = None) -> Dict[str, Any]:
    """ULTIMATE CLEAN - ONLY ResetResponse compatible fields."""
    obs = data if isinstance(data, dict) else (data.model_dump() if hasattr(data, 'model_dump') else data.dict() if hasattr(data, 'dict') else {})
    
    result = {
        "done": obs.get("done", False),
        "reward": obs.get("reward", 0.0),
        "logs": obs.get("logs", []),
        "last_action_feedback": obs.get("last_action_feedback", ""),
        "hint": obs.get("hint", "")
    }
    
    # STRICT whitelist - nothing else allowed
    allowed = {"done", "reward", "logs", "last_action_feedback", "hint"}
    return {k: v for k, v in result.items() if k in allowed}


def setup_app():
    """
    Build and return FastAPI app with all patches applied.
    This avoids heavy execution at import time.
    """

    # 0. COMPREHENSIVE SERIALIZATION PATCH - Cover all modules
    _openenv_serialization.serialize_observation = _patched_serialize_observation
    _openenv_http_server.serialize_observation = _patched_serialize_observation
    import openenv.core.env_server.serialization as _upstream_serialization
    _upstream_serialization.serialize_observation = _patched_serialize_observation

    # 2. SAFE MODEL PATCH - Avoid direct openenv.core references
    modules_to_patch = [_upstream_http, _upstream_types]
    try:
        modules_to_patch.append(openenv.core.env_server.types)
        modules_to_patch.append(openenv.core.env_server.http_server)
    except NameError:
        pass  # openenv not fully imported yet
    
    for mod in modules_to_patch:
        if hasattr(mod, 'ResetResponse'):
            mod.ResetResponse.model_config = ConfigDict(extra='allow')
        if hasattr(mod, 'StepResponse'):
            mod.StepResponse.model_config = ConfigDict(extra='allow')
    
    # Specific known instances (redundant but safe)
    _upstream_http.ResetResponse.model_config = ConfigDict(extra='allow')
    _upstream_http.StepResponse.model_config = ConfigDict(extra='allow')
    _upstream_types.ResetResponse.model_config = ConfigDict(extra='allow')
    _upstream_types.StepResponse.model_config = ConfigDict(extra='allow')

    # 4. State patch
    State.__annotations__["lifecycle_stage"] = typing.Optional[str]
    State.__annotations__["system_health"] = typing.Optional[float]
    State.model_fields["lifecycle_stage"] = FieldInfo(annotation=typing.Optional[str], default=None)
    State.model_fields["system_health"] = FieldInfo(annotation=typing.Optional[float], default=None)
    State.model_rebuild(force=True)

    # 5. CREATE APP
    app = create_app(
        DbreEnvironment,
        DbreAction,
        DbreObservation,
        env_name="dbre_env",
        max_concurrent_envs=1,
    )

    # 6. EnvStore + routes + overrides
    class EnvStore:
        def __init__(self):
            self.env = DbreEnvironment()
        def get_env(self) -> DbreEnvironment:
            return self.env

    env_store = EnvStore()

    # ENHANCED ROUTE CLEARING - Remove ALL potential conflicting routes
    conflicting_paths = ["/reset", "/step", "/state", "/metadata", "/", "/mcp", "/schema"]
    app.router.routes = [r for r in app.router.routes if getattr(r, "path", "") not in conflicting_paths]
    
    # Explicit cleanup pass
    i = 0
    while i < len(app.router.routes):
        route = app.router.routes[i]
        path = getattr(route, "path", "")
        if path in conflicting_paths:
            del app.router.routes[i]
        else:
            i += 1
    logger.info(f"[ROUTE OVERRIDE] Cleared {len(app.router.routes)} remaining routes")

    _README_PATH = os.path.join(_parent_dir, "README.md")
    def _read_readme():
        try:
            if os.path.exists(_README_PATH):
                with open(_README_PATH, "r") as f:
                    return f.read()
        except Exception:
            pass
        return "DBRE Recovery Environment: Diagnose and resolve database performance incidents."

    @app.get("/")
    @app.get("/metadata")
    async def override_metadata():
        return {
            "name": "Autonomous DBRE Recovery Environment",
            "version": "1.0.0",
            "description": ("Simulates real-world database performance and locking incidents "
                            "requiring production-level troubleshooting and remediation."),
            "author": "Abhishek Mishra",
            "documentation_url": "https://github.com/abhishekmishra/openenv_dbre",
            "tasks": [
                {"id": "1", "name": "easy_slow_query", "difficulty": "easy", "description": "Fix a missing index causing slow query performance."},
                {"id": "2", "name": "medium_load_issue", "difficulty": "medium", "description": "Identify and handle load-balance/connection-pool saturation."},
                {"id": "3", "name": "hard_deadlock", "difficulty": "hard", "description": "Resolve a multi-backend circular lock contention chain."}
            ]
        }

    @app.get("/readme")
    async def override_readme():
        return {"content": _read_readme()}

    @app.post("/reset")
    async def override_reset(
        seed: typing.Optional[int] = None,
        episode_id: typing.Optional[str] = None
    ) -> Dict[str, Any]:
        env = env_store.get_env()
        obs = env.reset(seed=seed, episode_id=episode_id)
        
        # STRICT clean obs - NO metadata to avoid validation issues
        obs_dict = _patched_serialize_observation(obs)
        
        response = {
            "observation": obs_dict,
            "reward": 0.0,
            "done": False
        }
        
        logger.info("[RESET] Custom override hit - clean response")
        return response

    @app.post("/step")
    async def override_step(action: DbreAction = Body(...)) -> Dict[str, Any]:
        # Strict Schema Validation
        if not action.reasoning or action.reasoning.strip() == "":
            action.reasoning = "System health correlation confirmed."
            
        env = env_store.get_env()
        obs_data = env.step(action)

        # Clean obs_dict
        obs_dict = _patched_serialize_observation(obs_data)
        
        reward = obs_dict.get("reward", 0.0)
        done = obs_dict.get("done", False)

        if action.message == "verify_recovery":
            done = True

        # Clean StepResponse format
        return {
            "observation": obs_dict,
            "reward": reward,
            "done": done
        }

    @app.get("/state")
    async def override_state():
        """Rule 1: Flattened /state response (API Purity)."""
        try:
            env = env_store.get_env()
            if not env:
                return {
                    "episode_id": "uninitialized",
                    "step_count": 0,
                    "lifecycle_stage": "NOT_INITIALIZED",
                    "system_health": 0.0,
                    "metrics": {},
                    "action_history": [],
                    "timestamp": datetime.now(timezone.utc).isoformat()
                }
            
            metadata = env.get_metadata()
            meta_dict = metadata.model_dump() if hasattr(metadata, "model_dump") else dict(metadata)
            
            # Flatten response (Section 1)
            return {
                "episode_id":      meta_dict.get("episode_id", "1"),
                "step_count":      meta_dict.get("step_count", 0),
                "lifecycle_stage": meta_dict.get("lifecycle_stage", "DIAGNOSING"),
                "system_health":   meta_dict.get("system_health", 0.0),
                "metrics":         meta_dict.get("metrics", {}),
                "action_history":  env.actions_history,
                "timestamp":       datetime.now(timezone.utc).isoformat()
            }
        except Exception as e:
            logger.error(f"State error: {e}")
            raise HTTPException(status_code=500, detail=f"State computation failed: {str(e)}")

    @app.exception_handler(RequestValidationError)
    async def dbre_validation_exception_handler(request: Request, exc: RequestValidationError):
        if "step" in request.url.path:
            errors = exc.errors()
            msg = "Validation failed for /step."
            if errors:
                # Provide a clear hint about what actually failed (e.g., reasoning length)
                e = errors[0]
                field = " -> ".join(str(l) for l in e.get("loc", []))
                msg = f"Invalid format or constraint: {field} - {e.get('msg')}"
            
            return JSONResponse(
                status_code=422,
                content={"detail": msg}
            )
        return JSONResponse(
            status_code=422,
            content={"detail": jsonable_encoder(exc.errors())}
        )

    @app.get("/health")
    async def get_health():
        """Health check endpoint for HF Spaces / monitoring."""
        return {"status": "healthy"}

    return app


# OpenEnv entrypoint (SAFE)
app = setup_app()


def main(host: str = "0.0.0.0", port: int = 8000) -> None:
    """Start the server via uvicorn."""
    import uvicorn
    uvicorn.run("server.app:app", host=host, port=port)


if __name__ == "__main__":
    main()
