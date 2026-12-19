import argparse
import asyncio
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import yaml

from finadvisor_api.ai_client import AIProvider, get_ai_provider
from finadvisor_api.research import (
    ResearchProvider,
    ResearchProviderError,
    ResearchSource,
    get_research_provider,
)


@dataclass(frozen=True)
class RegulatoryReviewProposal:
    rule_key: str
    rule_path: str
    query: str
    current_fields: dict[str, object]
    proposed_fields: dict[str, object]
    uncertainties: tuple[str, ...]
    sources: tuple[dict[str, object], ...]
    review_required: bool
    verification_state: str
    generated_at: str

    def to_dict(self) -> dict[str, object]:
        return {
            "rule_key": self.rule_key,
            "rule_path": self.rule_path,
            "query": self.query,
            "current_fields": self.current_fields,
            "proposed_fields": self.proposed_fields,
            "uncertainties": list(self.uncertainties),
            "sources": list(self.sources),
            "review_required": self.review_required,
            "verification_state": self.verification_state,
            "generated_at": self.generated_at,
        }


def _official_domain(url: str, official_domains: tuple[str, ...]) -> bool:
    try:
        hostname = urlsplit(url).hostname
    except ValueError:
        return False
    if hostname is None:
        return False
    hostname = hostname.lower().rstrip(".")
    return any(
        hostname == domain.lower().rstrip(".")
        or hostname.endswith(f".{domain.lower().rstrip('.')}")
        for domain in official_domains
    )


def _contains_verification_field(value: object) -> bool:
    if isinstance(value, dict):
        return any(
            key in {"verified", "verified_by"}
            or _contains_verification_field(item)
            for key, item in value.items()
        )
    if isinstance(value, list):
        return any(_contains_verification_field(item) for item in value)
    return False


def _parse_model_response(
    raw_response: str,
    *,
    evidence_urls: set[str],
) -> tuple[dict[str, object], tuple[str, ...]]:
    try:
        response = json.loads(raw_response)
    except json.JSONDecodeError as error:
        raise ValueError("The regulatory review response is not valid JSON") from error
    if not isinstance(response, dict):
        raise TypeError("The regulatory review response must be an object")
    proposed = response.get("proposed_fields")
    uncertainties = response.get("uncertainties")
    if not isinstance(proposed, dict):
        raise TypeError("The regulatory review response must contain proposed_fields")
    if not isinstance(uncertainties, list) or not all(
        isinstance(item, str) and item.strip() for item in uncertainties
    ):
        raise ValueError("The regulatory review response must contain uncertainties")
    if _contains_verification_field(proposed):
        raise ValueError("The regulatory review response cannot set verification fields")
    source_url = proposed.get("source_url")
    if source_url is not None:
        if not isinstance(source_url, str):
            raise TypeError("The proposed source_url must be a string")
        if source_url not in evidence_urls:
            raise ValueError(
                "The proposed source_url is not one of the retrieved evidence URLs"
            )
    return proposed, tuple(item.strip() for item in uncertainties)


def _review_prompt(
    *,
    rule_key: str,
    current_fields: dict[str, object],
    sources: tuple[ResearchSource, ...],
) -> str:
    return (
        "Compare the current regulatory YAML rule with the official-source evidence. "
        "Return JSON only with this shape: "
        '{"proposed_fields": {"field": "value"}, "uncertainties": ["text"]}. '
        "Do not set verified or verified_by. "
        "Never invent a source URL; source_url must be one of the evidence URLs. "
        "If the evidence is insufficient, leave the field unchanged and explain the uncertainty. "
        f"Rule key: {rule_key}. "
        f"Current fields: {json.dumps(current_fields, ensure_ascii=False)}. "
        f"Evidence: {json.dumps([source.model_dump(mode='json') for source in sources], ensure_ascii=False)}."
    )


async def review_regulatory_rule(
    *,
    rule_key: str,
    rule_path: str,
    query: str,
    current_fields: dict[str, object],
    official_domains: tuple[str, ...],
    research_provider: ResearchProvider,
    ai_provider: AIProvider,
    max_results: int = 5,
) -> RegulatoryReviewProposal:
    if not official_domains:
        raise ValueError("At least one official domain is required")
    search_results = await research_provider.search(query, max_results)
    official_results = [
        source
        for source in search_results
        if _official_domain(source.url, official_domains)
    ]
    if not official_results:
        raise ValueError("No official-domain source was found")

    sources: list[ResearchSource] = []
    for source in official_results[:max_results]:
        try:
            sources.append(await research_provider.fetch_page(source.url))
        except ResearchProviderError:
            continue
    if not sources:
        raise ValueError("No official source page could be extracted")

    evidence_urls = {source.url for source in sources}
    raw_response = await ai_provider.generate(
        _review_prompt(
            rule_key=rule_key,
            current_fields=current_fields,
            sources=tuple(sources),
        ),
        {
            "rule_key": rule_key,
            "rule_path": rule_path,
            "current_fields": current_fields,
            "sources": [
                source.model_dump(mode="json") for source in sources
            ],
        },
    )
    proposed_fields, uncertainties = _parse_model_response(
        raw_response,
        evidence_urls=evidence_urls,
    )
    return RegulatoryReviewProposal(
        rule_key=rule_key,
        rule_path=rule_path,
        query=query,
        current_fields=current_fields,
        proposed_fields=proposed_fields,
        uncertainties=uncertainties,
        sources=tuple(
            {
                "url": source.url,
                "title": source.title,
                "retrieved_at": source.retrieved_at.isoformat(),
            }
            for source in sources
        ),
        review_required=True,
        verification_state="pending",
        generated_at=datetime.now(UTC).isoformat(),
    )


def load_rule(
    *,
    file_path: Path,
    rule_path: str,
) -> tuple[str, dict[str, object]]:
    with file_path.open(encoding="utf-8") as source_file:
        document = yaml.safe_load(source_file)
    value: Any = document
    for component in rule_path.split("."):
        if isinstance(value, dict):
            if component not in value:
                raise ValueError(f"Rule path component not found: {component}")
            value = value[component]
        elif isinstance(value, list) and component.isdigit():
            index = int(component)
            if index >= len(value):
                raise ValueError(f"Rule path index out of range: {component}")
            value = value[index]
        else:
            raise ValueError(f"Invalid rule path component: {component}")
    if not isinstance(value, dict):
        raise TypeError("The selected rule must be an object")
    rule_key = value.get("key")
    if not isinstance(rule_key, str) or not rule_key.strip():
        rule_key = rule_path.rsplit(".", 1)[-1]
    return rule_key, value


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Create a human-review proposal from official-source evidence. "
            "This command never edits YAML or marks a rule verified."
        )
    )
    parser.add_argument("--file", type=Path, required=True)
    parser.add_argument("--rule-path", required=True)
    parser.add_argument("--query", required=True)
    parser.add_argument("--official-domain", action="append", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--max-results", type=int, default=5)
    return parser.parse_args()


async def _run(args: argparse.Namespace) -> None:
    rule_key, current_fields = load_rule(
        file_path=args.file,
        rule_path=args.rule_path,
    )
    research_provider = get_research_provider()
    if research_provider is None:
        raise RuntimeError("Tavily research is not configured")
    proposal = await review_regulatory_rule(
        rule_key=rule_key,
        rule_path=args.rule_path,
        query=args.query,
        current_fields=current_fields,
        official_domains=tuple(args.official_domain),
        research_provider=research_provider,
        ai_provider=get_ai_provider(),
        max_results=args.max_results,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(proposal.to_dict(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Proposal written to {args.output}")


def main() -> None:
    args = _parse_args()
    asyncio.run(_run(args))


if __name__ == "__main__":
    main()
