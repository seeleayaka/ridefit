from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import urllib.error
import urllib.request

from app.schemas.analysis import (
    FittingReportRequest,
    FittingReportResponse,
)
from app.services.local_fit_model import build_local_model_report


DEFAULT_AGENT_CONFIG_PATH = Path.home() / "Desktop" / "中转站信息.txt"
PROJECT_ROOT = Path(__file__).resolve().parents[3]
KNOWLEDGE_BASE_PATH = PROJECT_ROOT / "docs" / "bike-fitting-knowledge.md"
DEFAULT_MODEL = "gpt-5.4"
REQUEST_TIMEOUT_SECONDS = 60


@dataclass(frozen=True)
class AgentConfig:
    base_url: str
    api_key: str
    model: str

    @property
    def responses_endpoint(self) -> str:
        base = self.base_url.rstrip("/")
        if base.endswith("/v1"):
            return f"{base}/responses"
        return f"{base}/v1/responses"


def build_agent_fitting_report(
    request: FittingReportRequest,
    fallback: FittingReportResponse,
) -> FittingReportResponse:
    config = _load_agent_config()
    if config is None:
        return _local_or_rule_fallback(
            request,
            fallback,
            "未找到 vip 中转站配置",
        )

    try:
        raw_text = _call_responses_api(config, request, fallback)
        parsed = _parse_agent_json(raw_text)
        report = FittingReportResponse.model_validate(parsed)
        return _with_agent_context(report, f"报告来源：大模型 agent（{config.model} / vip 中转站）")
    except Exception as exc:
        return _local_or_rule_fallback(
            request,
            fallback,
            f"agent 调用失败：{type(exc).__name__}",
        )


def _local_or_rule_fallback(
    request: FittingReportRequest,
    fallback: FittingReportResponse,
    reason: str,
) -> FittingReportResponse:
    local_report = build_local_model_report(request, fallback)
    if local_report is not None:
        return _with_fallback_context(local_report, f"{reason}；已切换到本地小模型 fallback")

    return _with_fallback_context(fallback, f"报告来源：本地规则回退（{reason}，本地小模型不可用）")


def _load_agent_config() -> AgentConfig | None:
    configured_path = os.getenv("RIDEFIT_AGENT_CONFIG_PATH")
    path = Path(configured_path) if configured_path else DEFAULT_AGENT_CONFIG_PATH
    if not path.exists():
        return None

    text = _read_text_lossy(path)
    vip_match = re.search(r"https?://[^\s\"']*vip[^\s\"',]*", text, flags=re.IGNORECASE)
    if not vip_match:
        return None

    base_url = vip_match.group(0).rstrip("/,，")
    tail = text[vip_match.start() : vip_match.start() + 600]
    key_match = re.search(r"sk-[A-Za-z0-9_\-]{20,}", tail)
    if not key_match:
        return None

    model = _extract_model(tail) or DEFAULT_MODEL
    return AgentConfig(base_url=base_url, api_key=key_match.group(0), model=model)


def _read_text_lossy(path: Path) -> str:
    data = path.read_bytes()
    for encoding in ("utf-8-sig", "utf-8", "gb18030"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def _extract_model(text: str) -> str | None:
    explicit = re.search(r"gpt-[A-Za-z0-9_.-]+", text, flags=re.IGNORECASE)
    if explicit:
        return explicit.group(0)
    partial = re.search(r"(?<![A-Za-z])pt-[0-9][A-Za-z0-9_.-]*", text, flags=re.IGNORECASE)
    if partial:
        return "g" + partial.group(0)
    return None


def _call_responses_api(
    config: AgentConfig,
    request: FittingReportRequest,
    fallback: FittingReportResponse,
) -> str:
    payload = {
        "model": config.model,
        "input": [
            {"role": "system", "content": _system_prompt()},
            {"role": "user", "content": _user_prompt(request, fallback)},
        ],
        "temperature": 0.2,
    }
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    http_request = urllib.request.Request(
        config.responses_endpoint,
        data=body,
        headers={
            "Authorization": f"Bearer {config.api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(http_request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
            response_body = response.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:500]
        raise RuntimeError(f"agent HTTP {exc.code}: {detail}") from exc

    data = json.loads(response_body)
    text = _extract_response_text(data)
    if not text:
        raise RuntimeError("agent response has no text")
    return text


def _extract_response_text(data: object) -> str:
    if isinstance(data, dict):
        output_text = data.get("output_text")
        if isinstance(output_text, str):
            return output_text

        output = data.get("output")
        if isinstance(output, list):
            chunks: list[str] = []
            for item in output:
                if not isinstance(item, dict):
                    continue
                content = item.get("content")
                if isinstance(content, list):
                    for part in content:
                        if isinstance(part, dict):
                            text = part.get("text") or part.get("content")
                            if isinstance(text, str):
                                chunks.append(text)
            if chunks:
                return "\n".join(chunks)

        choices = data.get("choices")
        if isinstance(choices, list) and choices:
            first = choices[0]
            if isinstance(first, dict):
                message = first.get("message")
                if isinstance(message, dict) and isinstance(message.get("content"), str):
                    return message["content"]

    return ""


def _parse_agent_json(text: str) -> dict[str, object]:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?", "", cleaned, flags=re.IGNORECASE).strip()
        cleaned = re.sub(r"```$", "", cleaned).strip()

    try:
        value = json.loads(cleaned)
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start < 0 or end <= start:
            raise
        value = json.loads(cleaned[start : end + 1])

    if not isinstance(value, dict):
        raise ValueError("agent JSON root must be an object")
    return value


def _system_prompt() -> str:
    return (
        "你是 RideFit AI 的骑姿分析 agent。你只根据输入的人体姿态指标、问卷上下文、"
        "车身标点估算和已有规则草稿生成中文 fitting 报告。不要声称能诊断疾病，"
        "不要替代专业 bike fitting。建议必须谨慎、可执行、每次只调整一个变量。"
        "如果有效帧少或点位不完整，要优先建议重拍或补齐标点。"
        "必须只输出一个 JSON 对象，不要 Markdown，不要代码块。"
        "JSON schema: {"
        '"title": string, '
        '"executive_summary": string, '
        '"sections": [{"title": string, "body": string}], '
        '"recommendations": [{"title": string, "detail": string, "severity": "info|warning|danger"}], '
        '"agent_context": [string], '
        '"limitations": [string]'
        "}。"
    )


def _user_prompt(request: FittingReportRequest, fallback: FittingReportResponse) -> str:
    request_data = request.model_dump(mode="json")
    fallback_data = fallback.model_dump(mode="json")
    knowledge = {
        "膝角规则": "本项目报告的是膝关节内角。145-155 度通常可作为休闲骑行的一阶参考；低于 140 度可能伸展不足，高于 155 度可能过度伸展。",
        "调整原则": "每次只调整一个变量；坐垫高度建议 3-5 mm 小幅调整后用同一机位复拍。",
        "视频限制": "侧面 2D 视频无法判断膝盖内外摆、锁片旋转、足弓和左右不对称。",
        "把位解释": "把位 drop/reach 要结合目标和不适位置解释；舒适目标且腰背、手麻、颈肩紧张时要谨慎看待过大落差或过长 reach。",
    }
    knowledge_base = _load_knowledge_base()
    return (
        "请基于以下 RideFit AI 结构化输入生成最终报告。"
        "保留事实依据，避免夸大，输出必须是可被 json.loads 解析的 JSON。\n\n"
        f"领域规则摘要：{json.dumps(knowledge, ensure_ascii=False)}\n\n"
        f"完整知识库：\n{knowledge_base}\n\n"
        f"算法输入：{json.dumps(request_data, ensure_ascii=False)}\n\n"
        f"本地规则报告草稿：{json.dumps(fallback_data, ensure_ascii=False)}"
    )


def _load_knowledge_base() -> str:
    if not KNOWLEDGE_BASE_PATH.exists():
        return "Knowledge base file is missing. Use only the structured metrics and fallback report."
    return _read_text_lossy(KNOWLEDGE_BASE_PATH)


def _with_agent_context(
    report: FittingReportResponse,
    item: str,
) -> FittingReportResponse:
    context = [item, *report.agent_context]
    return report.model_copy(update={"agent_context": context})


def _with_fallback_context(
    report: FittingReportResponse,
    item: str,
) -> FittingReportResponse:
    context = [item, *report.agent_context]
    return report.model_copy(update={"agent_context": context})
