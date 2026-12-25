"""Tests of the energy records, with Home Assistant's real recorder and a simulated Neviweb."""

import asyncio
import json
import logging
from datetime import UTC, datetime
from itertools import accumulate
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.models import StatisticData
from homeassistant.components.recorder.statistics import get_last_statistics, list_statistic_ids
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from pytest_homeassistant_custom_component.common import MockConfigEntry, MockEntityPlatform

import custom_components.neviweb130.energy_records as module
from custom_components.neviweb130.const import DOMAIN
from custom_components.neviweb130.energy_records import (
    DAY,
    HOUR,
    EnergyRecords,
    Tables,
    day_of,
    days_of,
    hours_of,
    mismatch,
    month_of,
    next_month,
    parse_history,
    usage,
)

TZ = ZoneInfo("America/Toronto")


def utc(*args):
    return datetime(*args, tzinfo=UTC)


def local(*args):
    return datetime(*args, tzinfo=TZ).astimezone(UTC)


class FakeNeviweb:
    """Neviweb for one device: 46 hours, 31 days and 24 months, the last day and month unfinished."""

    def __init__(self, start, usage=lambda t: 100 + 10 * (t.hour % 7)):
        self.start, self.usage = start, usage
        self.per_unit = 1  # Wh (or mL) in one reported unit
        self.now = start
        self.missing = set()  # hours Neviweb doesn't return
        self.zeroed = set()  # hours returned as 0, although the day counts them
        self.calls = []

    def used(self):
        t = self.start
        while t <= self.now:
            yield t, self.usage(t)
            t += HOUR

    def _response(self, records):
        return [r | {"period": r["period"] / self.per_unit if self.per_unit != 1 else r["period"]} for r in records]

    def _list(self, key, length):
        groups = {}
        for t, value in self.used():
            groups[key(t)] = groups.get(key(t), 0) + value
        return [{"date": f"{k:%Y-%m-%dT%H}:00:00.000Z", "period": v} for k, v in sorted(groups.items())][-length:]

    async def async_get_device_hourly_stats(self, device_id, hc):
        self.calls.append("hours")
        records = [
            {"date": f"{t:%Y-%m-%dT%H}:00:00.000Z", "period": 0 if t in self.zeroed else v}
            for t, v in self.used()
            if t > self.now - 46 * HOUR
        ]
        return self._response([r for r in records if datetime.fromisoformat(r["date"]) not in self.missing])

    async def async_get_device_daily_stats(self, device_id, hc):
        self.calls.append("days")
        return self._response(self._list(day_of, 31))

    async def async_get_device_monthly_stats(self, device_id, hc):
        self.calls.append("months")
        return self._response(self._list(month_of, 24))

    def true(self, start):
        """Exact usage since a time."""
        return sum(v for t, v in self.used() if t >= start)


@pytest.fixture
async def records(hass):
    await hass.config.async_set_time_zone("America/Toronto")
    return EnergyRecords(hass, "1", "Bedroom", "TH1133CR")


async def written(hass):
    """Wait until the recorder has written everything (its async version doesn't wait for the last write)."""
    await hass.async_add_executor_job(get_instance(hass).block_till_done)


async def update(records, neviweb, now):
    neviweb.now = now
    values = await records.async_update(neviweb)
    await written(records.hass)
    return values


async def run(records, neviweb, end):
    while neviweb.now < end:
        values = await update(records, neviweb, neviweb.now + HOUR)
    return values


async def check_line(records):
    """The line is exactly the hours, with a running sum."""
    hours = await records._read("hours", "mean", utc(2000, 1, 1))
    assert await records._read("line", "state", utc(2000, 1, 1)) == hours
    sums = await records._read("line", "sum", utc(2000, 1, 1))
    assert list(sums.values()) == list(accumulate(hours.values()))


# -- pure functions ----------------------------------------------------------


def test_parse_skips_unusable_records():
    good = {"date": "2026-12-24T18:00:00.000Z", "period": 10}
    bad = [{"date": "2026-12-24T19:00:00.000Z", "period": None}, {"date": "x", "period": 1}, {}, None]
    assert parse_history([good, *bad], 1) == {utc(2026, 12, 24, 18): 10}
    assert parse_history(None, 1) == {}


def test_periods_accept_any_time():
    end_of_january = utc(2026, 1, 31, 22)
    assert next_month(end_of_january) == utc(2026, 2, 1)
    assert next_month(utc(2026, 12, 31, 23)) == utc(2027, 1, 1)
    assert days_of(end_of_january) == days_of(utc(2026, 1, 1)) and len(days_of(end_of_january)) == 31
    assert hours_of(end_of_january)[0] == utc(2026, 1, 31) and len(hours_of(end_of_january)) == 24


def test_mismatch():
    day = utc(2026, 12, 1)
    parts = [day + i * HOUR for i in range(24)]
    full = {h: 1 for h in parts}
    assert mismatch(24, parts, full) is None
    assert mismatch(25, parts, full) == 24
    assert mismatch(23, parts, full) == 24
    hole = dict(list(full.items())[1:])
    assert mismatch(30, parts, hole) is None  # the missing hour used 7
    assert mismatch(20, parts, hole) == 23


def test_usage_prefers_the_largest_known_period():
    december = utc(2026, 12, 1)
    # Two days of 10 an hour. Hours 5 and 6 of the first are missing; its total is known, not the second's
    hours = {december + i * HOUR: 10 for i in range(48) if i not in (5, 6)}
    tables = Tables(hours=hours, days={december: 225}, months={utc(2026, 11, 1): 2618, utc(2026, 10, 1): 500})
    end = december + 2 * DAY
    assert usage(tables, december, end) == 225 + 240
    assert usage(tables, december + HOUR, end) == 210 + 240  # not the whole first day: its hours
    assert usage(tables, december, december + 23 * HOUR) == 210
    assert usage(tables, utc(2026, 10, 1), end) == 500 + 2618 + 225 + 240
    # Not the whole month: its days, even if its total is known
    tables.days |= {utc(2026, 11, 29): 60, utc(2026, 11, 30): 70}
    assert usage(tables, utc(2026, 11, 29), end) == 130 + 225 + 240


# -- updates -----------------------------------------------------------------


async def test_new_day_month_and_year(records):
    neviweb = FakeNeviweb(utc(2025, 3, 1))
    values = await update(records, neviweb, local(2026, 12, 16, 14))
    assert values["total_usage"] == neviweb.true(utc(2025, 3, 1))
    assert values["daily_usage"] == neviweb.true(local(2026, 12, 16))
    # No cut at local midnight on the 1st: UTC month and year instead
    assert values["monthly_usage"] == neviweb.true(utc(2026, 12, 1))
    assert values["yearly_usage"] == neviweb.true(utc(2026, 1, 1))

    while neviweb.now < local(2027, 1, 3, 12):
        values = await update(records, neviweb, neviweb.now + HOUR)
        now = neviweb.now.astimezone(TZ)
        assert values["daily_usage"] == neviweb.true(local(now.year, now.month, now.day)), now
        assert values["total_usage"] == neviweb.true(utc(2025, 3, 1)), now
        if now.year == 2027:
            assert values["monthly_usage"] == values["yearly_usage"] == neviweb.true(local(2027, 1, 1)), now
    await check_line(records)
    assert not records._problems


async def test_daylight_saving_time(records):
    neviweb = FakeNeviweb(utc(2026, 1, 1))
    await update(records, neviweb, local(2026, 3, 6, 12))
    while neviweb.now < local(2026, 3, 10, 12):
        values = await update(records, neviweb, neviweb.now + HOUR)
        now = neviweb.now.astimezone(TZ)
        assert values["daily_usage"] == neviweb.true(local(now.year, now.month, now.day)), now


async def test_requests(records):
    neviweb = FakeNeviweb(utc(2026, 1, 1))
    await update(records, neviweb, utc(2026, 12, 16, 20))
    assert neviweb.calls == ["hours", "days", "months"]
    neviweb.calls.clear()
    await run(records, neviweb, utc(2026, 12, 18, 20))
    assert neviweb.calls.count("hours") == 48
    assert neviweb.calls.count("days") == 2
    assert neviweb.calls.count("months") == 0

    neviweb.calls.clear()
    await run(records, neviweb, utc(2027, 1, 2, 20))
    assert neviweb.calls.count("months") == 1

    # After a restart, the three lists are fetched once
    neviweb.calls.clear()
    restarted = EnergyRecords(records.hass, "1", "Bedroom", "TH1133CR")
    await update(restarted, neviweb, neviweb.now)
    await update(restarted, neviweb, neviweb.now)
    assert neviweb.calls == ["hours", "days", "months", "hours"]


async def test_new_device_does_not_ask_forever(records):
    neviweb = FakeNeviweb(utc(2026, 12, 16, 15))
    values = await update(records, neviweb, utc(2026, 12, 16, 16))
    assert values["total_usage"] == values["yearly_usage"] == neviweb.true(neviweb.start)
    neviweb.calls.clear()
    values = await run(records, neviweb, utc(2026, 12, 19, 16))
    assert neviweb.calls.count("months") == 0 and neviweb.calls.count("days") == 3
    assert values["total_usage"] == values["monthly_usage"] == values["yearly_usage"] == neviweb.true(neviweb.start)


@pytest.mark.parametrize("days", [1, 5, 40, 100])
async def test_outage(records, days):
    neviweb = FakeNeviweb(utc(2025, 3, 1))
    await update(records, neviweb, utc(2026, 8, 16, 20))
    values = await update(records, neviweb, neviweb.now + days * DAY)
    assert values["total_usage"] == neviweb.true(utc(2025, 3, 1))
    values = await run(records, neviweb, neviweb.now + 2 * DAY)
    assert values["total_usage"] == neviweb.true(utc(2025, 3, 1))
    await check_line(records)
    assert not records._problems


async def test_missing_hour_then_day_then_late_hour(records):
    neviweb = FakeNeviweb(utc(2026, 1, 1))
    await update(records, neviweb, utc(2026, 12, 24, 17))
    hole = utc(2026, 12, 24, 19)
    neviweb.missing = {hole}
    values = await update(records, neviweb, utc(2026, 12, 24, 20))
    # Unknown for now: not in the hours, and the day isn't finished
    assert values["total_usage"] == neviweb.true(utc(2026, 1, 1)) - neviweb.usage(hole)
    values = await run(records, neviweb, utc(2026, 12, 25, 1))
    assert values["total_usage"] == neviweb.true(utc(2026, 1, 1))  # known from the day
    assert hole not in await records._read("hours", "mean", hole, hole + HOUR)  # tables: only Neviweb's data
    await check_line(records)
    neviweb.missing = set()
    values = await run(records, neviweb, utc(2026, 12, 25, 3))
    assert hole in await records._read("hours", "mean", hole, hole + HOUR)
    await check_line(records)
    assert values["total_usage"] == neviweb.true(utc(2026, 1, 1))
    assert not records._problems


async def test_today_unknown_without_cut_at_midnight(records):
    neviweb = FakeNeviweb(utc(2026, 1, 1))
    await update(records, neviweb, local(2026, 12, 16, 12))
    midnight = local(2026, 12, 17)
    neviweb.missing = {midnight - HOUR, midnight}
    values = await run(records, neviweb, local(2026, 12, 17, 12))
    assert values["daily_usage"] is None and values["hourly_kwh_count"] is None
    assert values["monthly_usage"] is not None
    assert await records.async_usage(utc(2026, 12, 16), utc(2026, 12, 17)) == sum(
        v for t, v in neviweb.used() if day_of(t) == utc(2026, 12, 16)
    )


async def test_line_keeps_the_hours_of_a_former_version(records):
    neviweb = FakeNeviweb(utc(2026, 1, 1))
    old = {utc(2026, 12, 10, h): 100 for h in range(5)}
    rows = [StatisticData(start=h, state=0.1, sum=0.1 * (i + 1)) for i, h in enumerate(old)]
    module.async_add_external_statistics(records.hass, records._metadata("line"), rows)
    await written(records.hass)
    await update(records, neviweb, utc(2026, 12, 16, 20))
    assert await records._read("line", "state", utc(2026, 1, 1)) == old | records._tables.hours
    sums = await records._read("line", "sum", utc(2026, 1, 1))
    assert sums[neviweb.now] == 500 + sum(records._tables.hours.values())


async def test_usage_of_an_old_period(records):
    """Days and hours no longer in memory are read again."""
    neviweb = FakeNeviweb(utc(2026, 1, 1))
    await update(records, neviweb, utc(2026, 5, 10, 20))
    await run(records, neviweb, utc(2026, 5, 20, 20))
    await update(records, neviweb, utc(2026, 6, 15, 20))
    await update(records, neviweb, utc(2026, 7, 15, 20))
    await update(records, neviweb, utc(2026, 8, 10, 20))
    await update(records, neviweb, utc(2026, 9, 5, 20))
    assert records._since > utc(2026, 6, 1)
    start = local(2026, 5, 12)
    assert await records.async_usage(start) == neviweb.true(start)
    assert await records.async_usage(local(2026, 5, 2)) is None  # only days were recorded then


async def test_revised_hour(records):
    neviweb = FakeNeviweb(utc(2026, 1, 1))
    await update(records, neviweb, utc(2026, 12, 16, 20))
    old = neviweb.usage
    neviweb.usage = lambda t: old(t) + (500 if t == utc(2026, 12, 16, 10) else 0)
    values = await update(records, neviweb, utc(2026, 12, 16, 21))
    assert values["total_usage"] == neviweb.true(utc(2026, 1, 1))


async def test_contradiction_is_reported_then_cleared(hass, records):
    neviweb = FakeNeviweb(utc(2026, 1, 1))
    await update(records, neviweb, utc(2026, 12, 16, 20))
    neviweb.zeroed = {utc(2026, 12, 16, 22)}
    await run(records, neviweb, utc(2026, 12, 17, 2))
    issue = ir.async_get(hass).async_get_issue(DOMAIN, "records_mismatch_1")
    assert "day 2026-12-16" in issue.translation_placeholders["details"]
    neviweb.zeroed = set()
    await run(records, neviweb, utc(2026, 12, 17, 3))
    assert ir.async_get(hass).async_get_issue(DOMAIN, "records_mismatch_1") is None


async def test_nothing_is_written_without_changes(records, monkeypatch):
    neviweb = FakeNeviweb(utc(2026, 1, 1))
    await update(records, neviweb, utc(2026, 12, 16, 20))
    rows = []
    real = module.async_add_external_statistics
    monkeypatch.setattr(module, "async_add_external_statistics", lambda h, m, r: (rows.append(len(r)), real(h, m, r)))
    await update(records, neviweb, neviweb.now)
    assert rows == []
    await update(records, neviweb, neviweb.now + HOUR)
    assert rows == [1, 1]  # one row in the hours, one in the line


async def test_daily_and_monthly_lists_are_fetched_together(records):
    neviweb = FakeNeviweb(utc(2026, 1, 1))
    neviweb.now = utc(2026, 12, 16, 20)
    both = asyncio.Barrier(2)

    def wait_for_the_other(fetch):
        async def fetch_together(*args):
            await asyncio.wait_for(both.wait(), 5)
            return await fetch(*args)

        return fetch_together

    neviweb.async_get_device_daily_stats = wait_for_the_other(neviweb.async_get_device_daily_stats)
    neviweb.async_get_device_monthly_stats = wait_for_the_other(neviweb.async_get_device_monthly_stats)
    values = await records.async_update(neviweb)
    await written(records.hass)
    assert values["total_usage"] == neviweb.true(utc(2026, 1, 1))


async def test_failed_daily_request_keeps_the_hours(records):
    neviweb = FakeNeviweb(utc(2026, 1, 1))
    await update(records, neviweb, utc(2026, 12, 16, 23))
    daily = neviweb.async_get_device_daily_stats

    async def fail(*args):
        raise TimeoutError

    neviweb.async_get_device_daily_stats = fail
    values = await update(records, neviweb, utc(2026, 12, 17, 0))
    assert values["total_usage"] == neviweb.true(utc(2026, 1, 1))
    neviweb.async_get_device_daily_stats = daily
    await update(records, neviweb, utc(2026, 12, 17, 1))
    assert utc(2026, 12, 16) in records._tables.days


async def test_real_data(hass, records):
    """Bedroom TH1133CR, recorded 2026-12-24 22:07Z. Hour 19:00Z is missing."""
    data = json.loads((Path(__file__).parent / "th1133cr.json").read_text())

    class Recorded:
        async def async_get_device_hourly_stats(self, *args):
            return data["hourly"]

        async def async_get_device_daily_stats(self, *args):
            return data["daily"]

        async def async_get_device_monthly_stats(self, *args):
            return data["monthly"]

    values = await records.async_update(Recorded())
    await written(hass)
    assert values["marker"] == "2026-12-24T20:00:00.000Z"
    assert values["total_usage"] == values["yearly_usage"] == 76490  # 2560 + 73930
    assert values["monthly_usage"] == 73930
    assert values["daily_usage"] == 950  # 1290 - 210 - 130: from 05:00Z
    assert values["hourly_usage"] == 0
    assert not records._problems


async def test_entry_point_used_by_the_devices(hass, records):
    """async_update_device_energy_stats keeps its signature and the names it returned before."""
    from custom_components.neviweb130.devices import NeviwebDeviceStatsStore, default_device_stats
    from custom_components.neviweb130.helpers import async_update_device_energy_stats

    hass.data[DOMAIN] = {}
    store = NeviwebDeviceStatsStore(hass)
    neviweb = FakeNeviweb(utc(2026, 1, 1))
    neviweb.now = utc(2026, 12, 16, 20)
    stats = await async_update_device_energy_stats(hass, store, neviweb, 7, "Kitchen", "TH1123ZB")
    assert default_device_stats().keys() <= stats.keys()
    assert stats["flow_unit"] == "L"
    assert stats["total_usage"] == neviweb.true(utc(2026, 1, 1))
    assert stats["total_kwh_count"] == stats["total_usage"] / 1000
    assert store.get_device(7) is stats
    await written(hass)
    await store.async_save_now()


@pytest.mark.parametrize(("sku", "per_unit"), [("VA4220WF", 1), ("VA4220ZB", 1000)])
async def test_water_is_scaled_by_model(hass, records, sku, per_unit):
    """Wi-Fi valves report mL, Zigbee valves litres."""
    water = EnergyRecords(hass, "9", "Valve", sku, is_water=True)
    neviweb = FakeNeviweb(utc(2026, 1, 1), usage=lambda t: 21289 * (t.hour % 7))
    neviweb.per_unit = per_unit
    values = await update(water, neviweb, utc(2026, 12, 16, 20))
    assert values["total_usage"] == neviweb.true(utc(2026, 1, 1))
    assert await update(water, neviweb, neviweb.now) == values
    values = await run(water, neviweb, utc(2026, 12, 18, 3))
    assert values["total_usage"] == neviweb.true(utc(2026, 1, 1))
    assert values["total_kwh_count"] == values["total_usage"] / 1_000_000
    await check_line(water)
    assert not water._problems


async def test_units_of_the_statistics(hass, records):
    """The line is in kWh as before. The tables have no unit: the Energy dashboard must not offer them."""
    await update(records, FakeNeviweb(utc(2026, 12, 1)), utc(2026, 12, 16, 20))
    ids = await get_instance(hass).async_add_executor_job(list_statistic_ids, hass)
    units = {
        row["statistic_id"].removeprefix("neviweb130:energy_1"): row["statistics_unit_of_measurement"] for row in ids
    }
    assert units == {"": "kWh", "_hours": None, "_days": None}
    last = await get_instance(hass).async_add_executor_job(
        get_last_statistics, hass, 1, "neviweb130:energy_1", False, {"sum"}
    )
    assert last["neviweb130:energy_1"][0]["sum"] == sum(records._tables.hours.values()) / 1000


async def test_values_are_unknown_until_the_first_update(hass, records):
    """A valve without records must not look like it used no water."""
    from custom_components.neviweb130.devices import NeviwebDeviceStatsStore
    from custom_components.neviweb130.helpers import async_update_device_energy_stats

    hass.data[DOMAIN] = {}
    store = NeviwebDeviceStatsStore(hass)
    neviweb = FakeNeviweb(utc(2026, 12, 1))
    neviweb.now = utc(2026, 11, 1)  # no records yet
    names = [key for key in store.get_device(7) if "kwh" in key]
    stats = await async_update_device_energy_stats(hass, store, neviweb, 7, "Valve", "VA4220WF", is_water=True)
    assert len(names) == 7 and all(stats[name] is None for name in names)

    # Zeros saved by a former version, for a device never updated
    stats.update(dict.fromkeys(names, 0.0))
    await store.async_save_now()
    reloaded = NeviwebDeviceStatsStore(hass)
    await reloaded.async_load()
    assert all(reloaded.get_device(7)[name] is None for name in names)


@pytest.mark.parametrize(
    ("is_water", "unit", "daily", "state"), [(False, "kWh", 2560, 2.56), (True, "L", 21289, 21.289)]
)
async def test_usage_sensors(hass, records, is_water, unit, daily, state):
    """The sensors read the usages, and Home Assistant converts their unit."""
    from custom_components.neviweb130.const import USAGE_SENSORS
    from custom_components.neviweb130.devices import NeviwebDeviceStatsStore
    from custom_components.neviweb130.sensor import Neviweb130UsageSensor, usage_sensor_description

    store = NeviwebDeviceStatsStore(hass)
    hass.data[DOMAIN] = {"stats_store": store}
    sensors = [
        Neviweb130UsageSensor(
            client=None,
            device={"id": 7},
            device_name="Device",
            attribute=key,
            device_id="7",
            attr_info=None,
            coordinator=DataUpdateCoordinator(hass, logging.getLogger(__name__), name="test", config_entry=None),
            entity_description=usage_sensor_description(key, is_water),
            entry=MockConfigEntry(domain=DOMAIN),
        )
        for key in USAGE_SENSORS
    ]
    platform = MockEntityPlatform(hass, domain="sensor", platform_name=DOMAIN)
    await platform.async_add_entities(sensors)
    assert {hass.states.get(sensor.entity_id).state for sensor in sensors} == {"unknown"}

    store.get_device(7, create=True).update({"daily_usage": daily, "total_usage": 0})
    for sensor in sensors:
        sensor.async_write_ha_state()
    states = {sensor.entity_description.key: hass.states.get(sensor.entity_id) for sensor in sensors}
    assert float(states["daily_usage"].state) == state
    assert states["daily_usage"].attributes["unit_of_measurement"] == unit
    assert float(states["total_usage"].state) == 0
    assert states["yearly_usage"].state == "unknown"
    assert all("state_class" not in state.attributes for state in states.values())  # not for the Energy dashboard


def test_models_with_usage_sensors():
    from custom_components.neviweb130.const import USAGE_SENSORS
    from custom_components.neviweb130.sensor import get_attributes_for_model

    for model, sku in ((348, "TH1133CR"), (1123, "TH1123ZB"), (2506, "RM3250ZB"), (3150, "VA4220WF")):
        assert set(USAGE_SENSORS) <= set(get_attributes_for_model(model, sku)), sku
    for model, sku in ((3150, "VA4220WZ"), (6727, "TH6500WF")):  # no flow meter; other statistics
        assert not set(USAGE_SENSORS) & set(get_attributes_for_model(model, sku)), sku
