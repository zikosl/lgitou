"""Business team seats, given by hand (0001). SYNTHETIC."""

import pytest

from lguitou_api.accounts import admin, plans


def _user(db, email):
    db.execute("INSERT INTO users (email) VALUES (%s) ON CONFLICT DO NOTHING", (email,))
    return db.execute("SELECT id FROM users WHERE email = %s", (email,)).fetchone()[0]


@pytest.fixture
def team(db):
    people = [_user(db, f"{n}@example.test") for n in ("owner", "a", "b", "c")]
    admin.activate(db, people[0], "business", 30)
    return db, people


def _plan(db, user):
    return plans.current_plan(db, user).code


def test_two_more_accounts_and_no_fourth(team):
    db, (owner, a, b, c) = team
    assert [admin.add_seat(db, owner, a), admin.add_seat(db, owner, b)] == [2, 3]
    assert (_plan(db, a), _plan(db, b)) == ("business", "business")
    with pytest.raises(admin.AdminError, match="no free seat"):
        admin.add_seat(db, owner, c)
    assert _plan(db, c) == "free"


def test_only_a_team_plan_has_seats(db):
    owner, a = _user(db, "owner@example.test"), _user(db, "a@example.test")
    admin.activate(db, owner, "pro", 30)
    with pytest.raises(admin.AdminError, match="no running team plan"):
        admin.add_seat(db, owner, a)


def test_the_team_follows_a_renewal(team):
    db, (owner, a, *_) = team
    admin.add_seat(db, owner, a)
    renewal, _, _ = admin.activate(db, owner, "business", 30)
    assert db.execute(
        "SELECT array_agg(user_id ORDER BY seat_no) FROM subscription_members "
        "WHERE subscription_id = %s",
        (renewal,),
    ).fetchone()[0] == [owner, a]


def test_a_member_who_buys_their_own_plan_leaves_the_team_intact(team):
    db, (owner, a, *_) = team
    admin.add_seat(db, owner, a)
    admin.activate(db, a, "pro", 30)
    assert (_plan(db, a), _plan(db, owner)) == ("pro", "business")


def test_seat_taken_back(team):
    db, (owner, a, *_) = team
    admin.add_seat(db, owner, a)
    assert admin.remove_seat(db, owner, a) == 1
    assert _plan(db, a) == "free"
    with pytest.raises(admin.AdminError):
        admin.remove_seat(db, owner, owner)
