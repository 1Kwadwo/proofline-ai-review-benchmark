"""Provider definitions for AI code reviewers."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Provider:
    """Configuration for a single AI code review provider."""

    id: str
    display_name: str
    bot_logins: tuple[str, ...]
    check_run_name: str | None = None
    trigger_comment: str | None = None
    quota_markers: tuple[str, ...] = (
        "quota",
        "rate limit",
        "credit",
        "limit reached",
        "upgrade your plan",
    )

    def matches_author(self, login: str) -> bool:
        """Return True if a GitHub login belongs to this provider's bot."""
        normalized = login.lower().removesuffix("[bot]")
        return any(
            normalized == bot.lower().removesuffix("[bot]")
            for bot in self.bot_logins
        )


PROVIDERS: dict[str, Provider] = {
    "proofline": Provider(
        id="proofline",
        display_name="Proofline",
        bot_logins=("prooflinedev", "prooflinedev[bot]", "proofline", "proofline-dev", "proofline[bot]"),
        check_run_name="Proofline",
    ),
    "coderabbit": Provider(
        id="coderabbit",
        display_name="CodeRabbit",
        bot_logins=("coderabbitai", "coderabbitai[bot]"),
        check_run_name="CodeRabbit",
        trigger_comment="@coderabbitai review",
    ),
    "greptile": Provider(
        id="greptile",
        display_name="Greptile",
        bot_logins=("greptile-apps", "greptile-apps[bot]", "greptile"),
        check_run_name="Greptile Review",
        trigger_comment="@greptileai",
    ),
}


def get_provider(provider_id: str) -> Provider:
    """Look up a registered provider by ID."""
    if provider_id not in PROVIDERS:
        available = ", ".join(sorted(PROVIDERS))
        raise ValueError(f"Unknown provider {provider_id!r}. Available: {available}")
    return PROVIDERS[provider_id]
