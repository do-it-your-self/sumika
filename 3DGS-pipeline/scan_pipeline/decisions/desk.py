"""判断の入口。設定で選んだ役に答えを求め、答えと理由を記録する。"""

import hashlib
import json
import logging
from collections.abc import Mapping
from dataclasses import KW_ONLY, dataclass
from datetime import UTC, datetime
from typing import Any, get_args

from pydantic import BaseModel, ValidationError

from scan_pipeline.decisions.claude_judge import ClaudeJudge, ClaudeUnavailable
from scan_pipeline.decisions.point import Answer, DecisionPoint, Judge
from scan_pipeline.errors import NeedsPerson, PipelineError, describe_invalid
from scan_pipeline.records import Decision, RecordFile

logger = logging.getLogger(__name__)
WHOLE_SCAN = "scan"
MATERIAL = "material"
MARK_LENGTH = 8


def mark_material(material: BaseModel) -> str:
    """材料を見分ける印。人の答えに添えてもらい、別の結果を見て決めた答えを使わないようにする。"""
    return _digest(material)[:MARK_LENGTH]


def _digest(material: BaseModel) -> str:
    context = material.model_dump(mode="json")
    return hashlib.sha256(json.dumps(context, sort_keys=True).encode()).hexdigest()


@dataclass(frozen=True)
class Decided[A: Answer]:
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

    def judge_of(self, point: DecisionPoint) -> Judge:
        """設定で選んだ役。"""
        return self._judges[point.name]

    def decide[Material: BaseModel, A: Answer](
        self, point: DecisionPoint[Material, A], material: Material, subject: str = WHOLE_SCAN
    ) -> A:
        """subject は、何についての判断か。スキャン全体でなければ、物などの番号を渡す。"""
        return self.decide_each(point, {subject: material})[subject].answer

    def decide_each[Material: BaseModel, A: Answer](
        self, point: DecisionPoint[Material, A], materials: Mapping[str, Material]
    ) -> dict[str, Decided[A]]:
        """物ごとの判断を、まとめて求める。materials は、物などの番号ごとの材料。

        人の答えが足りなければ、足りないものを全部まとめて知らせる。
        """
        judge = self.judge_of(point)
        decided, waiting = {}, []
        for subject, material in materials.items():
            try:
                if judge is Judge.CLAUDE:
                    answered = self._ask_claude(point, material, subject)
                elif judge is Judge.HUMAN:
                    answer = self._read_human_answer(point, material, subject)
                    answered = Decided(judge, answer)
                else:
                    answered = Decided(judge, point.rule(material))
            except NeedsPerson as missing:
                waiting.append(str(missing))
                continue
            self._record(point, material, subject, answered)
            decided[subject] = answered
        if waiting:
            raise NeedsPerson("\n".join(waiting))
        return decided

    def _read_human_answer[Material: BaseModel, A: Answer](
        self, point: DecisionPoint[Material, A], material: Material, subject: str
    ) -> A:
        table = f"answers.{point.name}"
        given = self._answers.get(point.name)
        if subject != WHOLE_SCAN:
            table = f'{table}."{subject}"'
            given = (given or {}).get(subject)
        mark = mark_material(material)
        if not isinstance(given, dict) or given.get(MATERIAL) != mark:
            unused = ""
            if given is not None:
                unused = "今ある答えは、今の材料を見て決めたものではないので、使いません。"
            if point.has_page:
                raise NeedsPerson(
                    f"「{point.title}」を、人が決めてください。{unused}answer に {point.name} を"
                    "付けて流すと、答えるページのアドレスが出ます。答えてから、もう一度流すと進みます"
                )
            raise NeedsPerson(
                f"「{point.title}」を、人が決めてください。{unused}設定のファイルの [{table}] に "
                f'{MATERIAL} = "{mark}" と {_list_items(point.answer_type)} を書いて、'
                "もう一度流すと進みます。\n"
                f"材料: {material.model_dump_json()}"
            )
        try:
            answer = point.answer_type.model_validate(
                {name: value for name, value in given.items() if name != MATERIAL}
            )
        except ValidationError as error:
            raise PipelineError(
                f"設定のファイルの [{table}] が正しくありません\n{describe_invalid(error)}"
            ) from error
        fault = find_fault(point, material, answer)
        if fault is not None:
            raise PipelineError(
                f"設定のファイルの [{table}] が、材料と合いません: {fault}\n"
                f"材料: {material.model_dump_json()}"
            )
        return answer

    def _ask_claude[Material: BaseModel, A: Answer](
        self, point: DecisionPoint[Material, A], material: Material, subject: str
    ) -> Decided[A]:
        question = point.question(material)
        digest = self._claude.digest(question, point.answer_type)
        for record in self._records.read():
            asked = (record.point, record.subject, record.context_digest)
            if asked == (point.name, subject, digest):
                values = {**record.answer, "reason": record.reason}
                answer = point.answer_type.model_validate(values)
                return Decided(
                    Judge.CLAUDE,
                    answer,
                    digest=digest,
                    api_call_id=record.api_call_id,
                    meta=record.meta,
                )
        try:
            reply = self._claude.ask(question, point.answer_type, f"{point.name}:{subject}")
            fault = find_fault(point, material, reply.answer)
            if fault is not None:
                raise ClaudeUnavailable(f"答えが材料と合わない: {fault}", reply.call.id)
        except ClaudeUnavailable as unavailable:
            logger.warning(
                "「%s」は、Claude の答えを使えないので規則で決めます: %s", point.title, unavailable
            )
            return Decided(
                Judge.RULE,
                point.rule(material),
                fell_back=str(unavailable),
                api_call_id=unavailable.call_id,
            )
        meta = {"model": reply.call.model, "request_id": reply.call.request_id}
        return Decided(
            Judge.CLAUDE, reply.answer, digest=digest, api_call_id=reply.call.id, meta=meta
        )

    def _record(
        self, point: DecisionPoint, material: BaseModel, subject: str, decided: Decided
    ) -> None:
        answer = decided.answer
        logger.info(
            "「%s」（%s）を %s が決めました: %s", point.title, subject, decided.judge, answer
        )
        digest = decided.digest
        if digest is None:
            digest = _digest(material)
        self._records.append(
            Decision(
                stage_run_id=self._stage_run_id,
                point=point.name,
                subject=subject,
                judge=decided.judge,
                answer=answer.model_dump(mode="json", exclude={"reason"}),
                reason=answer.reason,
                context=material.model_dump(mode="json"),
                context_digest=digest,
                fell_back=decided.fell_back,
                api_call_id=decided.api_call_id,
                meta=decided.meta,
                created_at=datetime.now(UTC),
            )
        )


def find_fault[Material: BaseModel, A: Answer](
    point: DecisionPoint[Material, A], material: Material, answer: A
) -> str | None:
    if point.find_fault is None:
        return None
    return point.find_fault(material, answer)


def _list_items(answer_type: type[BaseModel]) -> str:
    """答えに書く項目の名前。表を並べる項目には、表の中の項目も添える。"""
    names = []
    for name, field in answer_type.model_fields.items():
        tables = [item for item in get_args(field.annotation) if _is_table(item)]
        if tables:
            name = f"{name}（{_list_items(tables[0])} の表の並び）"
        names.append(name)
    return "、".join(names)


def _is_table(item: Any) -> bool:
    return isinstance(item, type) and issubclass(item, BaseModel)
