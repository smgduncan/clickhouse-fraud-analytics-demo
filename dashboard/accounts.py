"""Presentation names for synthetic accounts in the prepared data set."""

from generator.events import DEMO_ACCOUNT, LINKED_ACCOUNT


FEATURED_ACCOUNTS = {
    DEMO_ACCOUNT: "afg-alice",
    LINKED_ACCOUNT: "afg-james",
}


def account_label(account_id: str) -> str:
    """Keep the established ClickHouse key while showing an `afg-xxxxx` name."""
    if account_id in FEATURED_ACCOUNTS:
        return FEATURED_ACCOUNTS[account_id]
    if account_id.startswith("AFG-") and account_id[4:].isdigit():
        return f"afg-{int(account_id[4:]):05d}"
    return account_id.lower()
