from datetime import datetime
from openenv.core.env_server.types import Action, Observation
from pydantic import Field, BaseModel
from typing import List, Dict, Any, Optional, ClassVar, Literal


class DbreAction(Action):
    """
    Defines an action requested by the agent to be executed by the environment.
    """

    model_config = {"extra": "allow"}

    VALID_ACTIONS: ClassVar[List[str]] = [
        "inspect_logs",
        "analyze_query",
        "check_locks",
        "add_index",
        "kill_query",
        "optimize_query",
        "scale_resources",
        "restart_db",
        "verify_recovery",
        "STOP",
    ]


    message: Literal[*VALID_ACTIONS] = Field(
        ...,
        description="Action identifier. Must be one of the supported operations.",
        json_schema_extra={"example": "inspect_logs"},
    )

    reasoning: str = Field(
        default="[Fallback] Action chosen based on system metrics correlation and DBRE heuristics.",
        description="Agent's reasoning for choosing this action (required for explainability).",
    )


class DbreObservation(Observation):
    """
    Represents the outcome of an action executed by the environment.
    """

    model_config = {"extra": "allow"}

    logs: List[str] = Field(default_factory=list)

    last_action_feedback: str = Field(default="")

    hint: str = Field(default="")

    done: bool = Field(default=False)

    reward: float = Field(default=0.0)

    metadata: Dict[str, Any] = Field(default_factory=dict)

    result_type: Optional[Literal["diagnostic", "remediation", "failure"]] = Field(
        default=None
    )


class DbreState(BaseModel):
    """
    Internal state of the environment (partial observability safe).
    """

    model_config = {"extra": "allow"}

    step_count: int = Field(default=0)

    status: str = Field(default="not_initialized", description="Environment status")

    message: Optional[str] = Field(default="Call reset() first.", description="Status message")

    lifecycle_stage: Optional[str] = Field(default="NOT_INITIALIZED", description="Lifecycle stage")

    system_health: float = Field(default=0.0)

    metrics: Dict[str, Any] = Field(default_factory=dict)

    action_history: List[str] = Field(default_factory=list)

    # ✅ NEW (NO BREAKAGE)
    lifecycle_stage: Optional[str] = Field(
        default=None,
        description="Current lifecycle stage (DIAGNOSING | ANALYZING | REMEDIATING | VERIFIED)",
    )

    # ✅ NEW (OPTIONAL BUT STRONG)
    timestamp: Optional[str] = Field(
        default_factory=lambda: datetime.utcnow().isoformat(),
        description="ISO timestamp of the current state snapshot",
    )