import hashlib
from dataclasses import dataclass
from datetime import datetime, timezone
from string import Formatter


def prompt_checksum(template: str) -> str:
    return hashlib.sha256(
        template.encode("utf-8")
    ).hexdigest()


def validate_template(template: str):
    if not template.strip():
        raise ValueError("Prompt cannot be empty")

    if len(template) > 20000:
        raise ValueError("Prompt is too long")

    variables = set()

    for _, field, spec, conversion in Formatter().parse(template):
        if field is None:
            continue

        if field not in {"role", "task"}:
            raise ValueError(f"Unsupported variable: {field}")

        if spec or conversion:
            raise ValueError("Unsupported formatting")

        variables.add(field)

    if "task" not in variables:
        raise ValueError("Missing task variable")

    return sorted(variables)


@dataclass(frozen=True)
class PromptVersion:
    name: str
    version: int
    template: str
    checksum: str
    created_at: str


def create_prompt_version(
    name: str,
    version: int,
    template: str,
) -> PromptVersion:

    if not name.strip():
        raise ValueError("Invalid prompt name")

    if version < 1:
        raise ValueError("Invalid version")

    validate_template(template)

    return PromptVersion(
        name=name.strip(),
        version=version,
        template=template,
        checksum=prompt_checksum(template),
        created_at=datetime.now(timezone.utc).isoformat(),
    )


def render_prompt(
    prompt: PromptVersion,
    role: str,
    task: str,
) -> str:

    if prompt_checksum(prompt.template) != prompt.checksum:
        raise ValueError("Prompt integrity check failed")

    validate_template(prompt.template)

    return prompt.template.format(
        role=role,
        task=task,
    )
