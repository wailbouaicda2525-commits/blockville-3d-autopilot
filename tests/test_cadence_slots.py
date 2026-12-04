"""Daily US-Eastern slots: 08:00 · 12:30 · 19:00 ET, three videos a day.

Owner policy change (2026-12-03): the randomized 4 h-5 h window is replaced by
three fixed slots on US time. The external clock pings every 15 minutes, so the
planner has to answer one question per ping: "did a slot just pass unpublished?"
"""
import datetime as dt

import blockville_cadence as cadence

UTC = dt.timezone.utc
TZ = cadence.eastern_tz()


def et(year, month, day, hour, minute):
    """A wall-clock moment in New York, expressed in UTC."""
    return dt.datetime(year, month, day, hour, minute, tzinfo=TZ).astimezone(UTC)


def history_published_at(moment):
    if moment is None:
        return {"episodes": []}
    return {"episodes": [{"status": "sent", "published_at_utc": moment.isoformat()}]}


def plan(now, last=None):
    return cadence.plan_slot_run(history_published_at(last), now=now)


def test_the_three_slots_are_morning_lunch_and_dinner_on_us_time():
    assert cadence.DEFAULT_SLOTS_ET == ((8, 0), (12, 30), (19, 0))
    plan_body = plan(et(2026, 12, 3, 8, 10)).get("slots_et")
    assert plan_body == ["08:00", "12:30", "19:00"]


def test_nothing_publishes_before_the_first_slot():
    result = plan(et(2026, 12, 3, 7, 50), last=et(2026, 12, 2, 19, 5))
    assert result["due"] is False
    assert "08:00 ET" in result["reason"]


def test_the_morning_slot_publishes_just_after_08_et():
    result = plan(et(2026, 12, 3, 8, 10), last=et(2026, 12, 2, 19, 5))
    assert result["due"] is True
    assert "08:00 ET" in result["reason"]
    assert result["sleep_seconds"] == 0.0, "the workflow never sleeps on the slots"


def test_a_slot_is_served_exactly_once():
    # published at 08:05, the next ping at 08:20 must not publish again
    result = plan(et(2026, 12, 3, 8, 20), last=et(2026, 12, 3, 8, 5))
    assert result["due"] is False
    assert "12:30 ET" in result["reason"]


def test_lunch_and_dinner_fire_on_their_own_slots():
    lunch = plan(et(2026, 12, 3, 12, 40), last=et(2026, 12, 3, 8, 5))
    assert lunch["due"] is True and "12:30 ET" in lunch["reason"]
    dinner = plan(et(2026, 12, 3, 19, 10), last=et(2026, 12, 3, 12, 40))
    assert dinner["due"] is True and "19:00 ET" in dinner["reason"]


def test_after_dinner_the_day_is_closed_until_tomorrow():
    result = plan(et(2026, 12, 3, 21, 0), last=et(2026, 12, 3, 19, 5))
    assert result["due"] is False


def test_a_missed_slot_is_caught_up_once_not_three_times():
    # nothing published since yesterday evening, the morning slot is long gone
    caught = plan(et(2026, 12, 3, 11, 0), last=et(2026, 12, 2, 19, 5))
    assert caught["due"] is True
    assert "catch-up" in caught["reason"]
    # …and right after that catch-up nothing else fires
    after = plan(et(2026, 12, 3, 11, 20), last=et(2026, 12, 3, 11, 5))
    assert after["due"] is False


def test_the_minimum_gap_protects_against_a_back_to_back_second_video():
    # a 12:00 publish must not be followed by the 12:30 slot at 12:35
    result = plan(et(2026, 12, 3, 12, 35), last=et(2026, 12, 3, 12, 0))
    assert result["due"] is False
    assert "الحد الأدنى" in result["reason"]


def test_daylight_saving_is_handled_automatically():
    # 08:00 EDT (July) is 12:00 UTC; 08:00 EST (January) is 13:00 UTC
    summer = cadence.slot_datetimes(dt.date(2026, 7, 15), cadence.DEFAULT_SLOTS_ET, TZ)[0]
    winter = cadence.slot_datetimes(dt.date(2026, 1, 15), cadence.DEFAULT_SLOTS_ET, TZ)[0]
    assert summer.hour == 12 and winter.hour == 13


def test_the_first_episode_of_a_stream_publishes_immediately():
    result = plan(et(2026, 12, 3, 9, 0), last=None)
    assert result["due"] is True
    assert "أول حلقة" in result["reason"]


def test_the_planner_payload_still_has_the_keys_the_workflows_read():
    result = plan(et(2026, 12, 3, 12, 40), last=et(2026, 12, 3, 8, 5))
    for key in ("due", "reason", "target_utc", "sleep_seconds", "planned_gap_hours",
                "next_slot_utc", "slots_et", "timezone"):
        assert key in result, key
    assert result["timezone"] == "America/New_York"
    assert result["planned_gap_hours"] == 4.583 or 4.5 < result["planned_gap_hours"] < 4.7


def test_plan_next_run_keeps_the_old_entry_point_working():
    result = cadence.plan_next_run(history_published_at(et(2026, 12, 2, 19, 5)))
    assert "due" in result and result["timezone"] == "America/New_York"
