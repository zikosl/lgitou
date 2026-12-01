"""Cut an answer down to what the plan shows (docs/decisions/0009, P5).

Done here, on the server: what is left out never leaves it. Contacts are never
part of it: every offer that is shown is shown whole (decision 0001).
"""

from collections.abc import Sequence

from lguitou_api.accounts.plans import Access
from lguitou_api.search import results


def newest_first(offers: Sequence[results.Offer]) -> tuple[results.Offer, ...]:
    return tuple(sorted(offers, key=lambda o: (o.posted_at, o.id), reverse=True))


def cut(found: results.Results, access: Access) -> tuple[results.Results, int]:
    """The result page of this plan and how many offers it leaves out.

    Without the comparison, the offers of a product come newest first, never by
    price. With a limit, the best groups are served first.
    """
    limit = access.offers_per_search
    if limit is None and access.comparison:
        return found, 0
    groups, hidden, left = [], 0, limit
    for group in found.groups:
        offers = group.offers if access.comparison else newest_first(group.offers)
        shown = offers if left is None else offers[:left]
        if left is not None:
            left -= len(shown)
        hidden += len(offers) - len(shown)
        if shown:
            groups.append(group.with_offers(shown))
    only_old = bool(groups) and all(o.old for g in groups for o in g.offers)
    best = groups[0].tier if groups else results.Tier.NOT_FOUND
    return (
        results.Results(
            best, tuple(groups), only_old, found.category, found.similar_hidden
        ),
        hidden,
    )
