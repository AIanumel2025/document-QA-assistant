"""Preview-only delivery boundary; live Slack integration is intentionally deferred."""

from dataclasses import dataclass
from typing import Any, Protocol

from .schemas import AnswerResult, ResultStatus


class Delivery(Protocol):
    def deliver(self, payload: dict[str, Any]) -> None: ...


@dataclass(frozen=True)
class SlackPayloadPreview:
    kind: str
    text: str
    metadata: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {"kind": self.kind, "text": self.text, "metadata": self.metadata}


def preview_payload(result: AnswerResult, conversation_id: str,
                    unresolved_id: int | None = None) -> SlackPayloadPreview:
    if result.status is ResultStatus.ANSWERED:
        return SlackPayloadPreview("validated_answer", result.answer or "", {
            "conversation_id": conversation_id, "status": result.status.value,
        })
    if result.status is ResultStatus.ABSTAINED:
        return SlackPayloadPreview("unresolved_question", result.answer or "", {
            "conversation_id": conversation_id, "unresolved_id": unresolved_id,
            "status": result.status.value, "reason": result.reason,
        })
    raise ValueError("only validated answers and unresolved notifications are deliverable")
