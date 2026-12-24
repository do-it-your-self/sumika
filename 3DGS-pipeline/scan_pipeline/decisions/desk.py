"""判断の入口。設定で選んだ役に答えを求め、答えと理由を記録する。"""

import hashlib
import json
import logging
from collections.abc import Mapping
from dataclasses import KW_ONLY, dataclass
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, ValidationError

from scan_pipeline.decisions.claude_judge import ClaudeJudge, ClaudeUnavailable
from scan_pipeline.decisions.point import Answer, DecisionPoint, Judge
from scan_pipeline.errors import NeedsPerson, PipelineError, describe_invalid
from scan_pipeline.records import Decision, RecordFile

logger = logging.getLogger(__name__)
WHOLE_SCAN = "scan"


@dataclass(frozen=True)
class _Decided[A: Answer]:
    """答えと、それをどう決めたか。項目の意味は Decision と同じ。"""

    judge: Judge
    answer: A
    _: KW_ONLY
    digest: str | None = None
    fell_back: str | None = None
    api_call_id: str | None = None
    meta: dict[str, Any] | None = None


class DecisionDesk:
    def __init__(
        self,
        *,
        stage_run_id: str,
        judges: Mapping[str, Judge],
        answers: Mapping[str, dict[str, Any]],
        records: RecordFile[Decision],
        claude: ClaudeJudge | None,
    ):
        """claude は、任せる判断が 1 つも無ければ要らない。"""
        self._stage_run_id = stage_run_id
        self._judges = judges
        self._answers = answers
        self._records = records
        self._claude = claude

    def decide[Material: BaseModel, A: Answer](
        self, point: DecisionPoint[Material, A], material: Material, subject: str = WHOLE_SCAN
    ) -> A:
        """subject は、何についての判断か。スキャン全体でなければ、物などの番号を渡す。"""
        judge = self._judges[point.name]
        if judge is Judge.CLAUDE:
            decided = self._ask_claude(point, material, subject)
        elif judge is Judge.HUMAN:
            decided = _Decided(judge, self._read_human_answer(point, material, subject))
        else:
            decided = _Decided(judge, point.rule(material))
        self._record(point, material, subject, decided)
        return decided.answer

    def _read_human_answer[Material: BaseModel, A: Answer](
        self, point: DecisionPoint[Material, A], material: Material, subject: str
    ) -> A:
        table = f"answers.{point.name}"
        given = self._answers.get(point.name)
        if subject != WHOLE_SCAN:
            table = f'{table}."{subject}"'
            given = (given or {}).get(subject)
        if given is None:
            items = "、".join(point.answer_type.model_fields)
            raise NeedsPerson(
                f"「{point.title}」を、人が決めてください。設定のファイルの [{table}] に {items} を"
                f"書いて、もう一度流すと進みます。\n材料: {material.model_dump_json()}"
            )
        try:
            return point.answer_type.model_validate(given)
        except ValidationError as error:
            raise PipelineError(
                f"設定のファイルの [{table}] が正しくありません\n{describe_invalid(error)}"
            ) from error

    def _ask_claude[Material: BaseModel, A: Answer](
        self, point: DecisionPoint[Material, A], material: Material, subject: str
    ) -> _Decided[A]:
        question = point.question(material)
        digest = self._claude.digest(question, point.answer_type)
        for record in self._records.read():
            asked = (record.point, record.subject, record.context_digest)
            if asked == (point.name, subject, digest):
                values = {**record.answer, "reason": record.reason}
                answer = point.answer_type.model_validate(values)
                return _Decided(
                    Judge.CLAUDE,
                    answer,
                    digest=digest,
                    api_call_id=record.api_call_id,
                    meta=record.meta,
                )
        try:
            reply = self._claude.ask(question, point.answer_type, f"{point.name}:{subject}")
        except ClaudeUnavailable as unavailable:
            logger.warning(
                "「%s」は、Claude の答えを使えないので規則で決めます: %s", point.title, unavailable
            )
            return _Decided(
                Judge.RULE,
                point.rule(material),
                fell_back=str(unavailable),
                api_call_id=unavailable.call_id,
            )
        meta = {"model": reply.call.model, "request_id": reply.call.request_id}
        return _Decided(
            Judge.CLAUDE, reply.answer, digest=digest, api_call_id=reply.call.id, meta=meta
        )

    def _record(
        self, point: DecisionPoint, material: BaseModel, subject: str, decided: _Decided
    ) -> None:
        answer = decided.answer
        logger.info(
            "「%s」（%s）を %s が決めました: %s", point.title, subject, decided.judge, answer
        )
        context = material.model_dump(mode="json")
        digest = decided.digest
        if digest is None:
            digest = hashlib.sha256(json.dumps(context, sort_keys=True).encode()).hexdigest()
        self._records.append(
            Decision(
                stage_run_id=self._stage_run_id,
                point=point.name,
                subject=subject,
                judge=decided.judge,
                answer=answer.model_dump(mode="json", exclude={"reason"}),
                reason=answer.reason,
                context=context,
                context_digest=digest,
                fell_back=decided.fell_back,
                api_call_id=decided.api_call_id,
                meta=decided.meta,
                created_at=datetime.now(UTC),
            )
        )
