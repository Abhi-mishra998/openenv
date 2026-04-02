"""DBRE Inference Types

Precise type definitions for payloads, configs, and results.
"""

from typing import TypedDict, NotRequired
from typing_extensions import NotRequired  # For Python <3.11 compatibility

class ActionResponse(TypedDict):
    action: str
    reasoning: str

class Metrics(TypedDict):
    cpu_usage: float
    latency_ms: float
    lock_wait_count: int
    active_connections: int

class Metadata(TypedDict):
    lifecycle_stage: str
    system_health: float
    diagnosed: bool
    root_cause_fixed: bool
    action_trace: list[dict[str, str | int]]
    metrics: Metrics
    objective: str
    difficulty: str
    final_score: NotRequired[float]
    score: NotRequired[float]
    verified: NotRequired[bool]

class Observation(TypedDict):
    logs: list[str]
    last_action_feedback: str
    metadata: Metadata

class EpisodePayload(TypedDict):
    observation: NotRequired[Observation]
    metadata: NotRequired[Metadata]
    reward: float
    done: bool
    error: NotRequired[str]

class EpisodeResult(TypedDict):
    task_id: str
    label: str
    score: float
    steps: int
    verified: bool
    error: NotRequired[str]
