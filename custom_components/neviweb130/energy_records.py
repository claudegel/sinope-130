"""Energy (and water) records of one device.

Neviweb is the only source of truth. Its records are kept as received in three tables, and
everything we report is computed from them:

    hours   one row per UTC hour
    days    one row per finished UTC day
    months  one row per finished UTC month

A row holds the amount used in the period that begins at its start time. The tables never hold
a value computed by us. A missing row means "unknown", a row with 0 means "nothing used".

They are stored in Home Assistant's long-term statistics. A usage is computed directly from them,
with the largest periods available: see usage().

A fourth statistic, the "line", is for the Energy dashboard only: the hours with a running sum. It
has nothing for the time before the first hours, nor for missing hours, so its total can be smaller
than ours.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.models import StatisticData, StatisticMeanType, StatisticMetaData
from homeassistant.components.recorder.statistics import async_add_external_statistics, statistics_during_period
from homeassistant.const import UnitOfEnergy, UnitOfVolume
from homeassistant.core import HomeAssistant
from homeassistant.helpers.issue_registry import IssueSeverity, async_create_issue, async_delete_issue
from homeassistant.util import dt as dt_util

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

HOUR = timedelta(hours=1)
DAY = timedelta(days=1)
_EPOCH = datetime(2000, 1, 1, tzinfo=UTC)

# Convention: a "usage" is always an integer, in Wh for electricity and in mL for water: the finest
# units Neviweb reports. Only what leaves this module is converted, to kWh or m³: the line and the
# values of the devices.
WH_PER_KWH = 1000
ML_PER_M3 = 1_000_000

# Neviweb's amounts are multiplied by a scale to get there. Only the models (SKU) whose scale is not 1
# are listed.
SCALES = {
    # Zigbee valves report litres. Compared with the Neviweb app for VA4220ZB only (issue #555)
    "VA4220ZB": 1000,
    "VA4221ZB": 1000,
    "ACT4220ZB-M": 1000,
    "ACT4221ZB-M": 1000,
}

type Table = dict[datetime, int]


# ─────────────────────────────────────────────
# Pure functions: no Home Assistant, no I/O
# ─────────────────────────────────────────────


@dataclass
class Tables:
    """The three tables, as {UTC start: usage}."""

    hours: Table = field(default_factory=dict)
    days: Table = field(default_factory=dict)
    months: Table = field(default_factory=dict)


def day_of(t: datetime) -> datetime:
    """Return the start of the UTC day containing t."""
    return t.replace(hour=0, minute=0, second=0, microsecond=0)


def month_of(t: datetime) -> datetime:
    """Return the start of the UTC month containing t."""
    return day_of(t).replace(day=1)


def next_month(t: datetime) -> datetime:
    """Return the start of the UTC month after the one containing t."""
    return month_of(month_of(t) + 32 * DAY)


def hours_of(t: datetime) -> list[datetime]:
    """Return the 24 hours of the UTC day containing t."""
    day = day_of(t)
    return [day + i * HOUR for i in range(24)]


def days_of(t: datetime) -> list[datetime]:
    """Return the days of the UTC month containing t."""
    month = month_of(t)
    return [month + i * DAY for i in range((next_month(month) - month).days)]


def parse_history(history: Any, scale: int) -> Table:
    """Convert Neviweb's [{date, period}, ...] to a table. Unusable records are skipped."""
    table: Table = {}
    for record in history or []:
        try:
            start = dt_util.parse_datetime(record["date"])
            value = record["period"]
        except (KeyError, TypeError):
            continue
        if start is None or isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
            continue
        start = dt_util.as_utc(start)
        if start.minute or start.second or start.microsecond:
            continue
        table[start] = round(value * scale)
    return table


def finished(table: Table) -> Table:
    """Drop the last record of a daily or monthly list: that period is still running."""
    last = max(table, default=None)
    return {start: value for start, value in table.items() if start != last}


def changes(old: Table, new: Table) -> Table:
    """Return the rows of new that are missing from old or different. New data always wins."""
    return {start: value for start, value in new.items() if old.get(start) != value}


def mismatch(total: int, parts: list[datetime], table: Table) -> int | None:
    """Compare a day with its hours, or a month with its days.

    Return the sum of the parts if it contradicts the total, None if all is well. When parts are
    missing, a smaller sum is normal: the difference is what the missing parts used.
    """
    known = [table[p] for p in parts if p in table]
    subtotal = sum(known)
    if subtotal > total or (len(known) == len(parts) and subtotal != total):
        return subtotal
    return None


def day_usage(tables: Tables, day: datetime) -> int:
    """Return the total of a day if it is known, else the sum of its known hours."""
    if day in tables.days:
        return tables.days[day]
    return sum(tables.hours.get(h, 0) for h in hours_of(day))


def month_usage(tables: Tables, month: datetime) -> int:
    """Return the total of a month if it is known, else the sum of its days."""
    if month in tables.months:
        return tables.months[month]
    return sum(day_usage(tables, d) for d in days_of(month))


def usage(tables: Tables, start: datetime, end: datetime) -> int:
    """Return the usage between two whole hours: whole months, then whole days, then hours.

    A total includes the hours or days missing from the finer tables, so it is never smaller than
    the sum of its parts (mismatch() reports it otherwise). Only a period entirely between start and
    end can be used. What is missing from all the tables is not estimated.
    """
    total = 0
    t = start
    while t < end:
        if t == month_of(t) and next_month(t) <= end:
            total += month_usage(tables, t)
            t = next_month(t)
        elif t == day_of(t) and t + DAY <= end:
            total += day_usage(tables, t)
            t += DAY
        else:
            total += tables.hours.get(t, 0)
            t += HOUR
    return total


# ─────────────────────────────────────────────
# Storage and updates
# ─────────────────────────────────────────────


class EnergyRecords:
    """Records of one device: update them from Neviweb, and read the values computed from them."""

    def __init__(self, hass: HomeAssistant, device_id: str, name: str, sku: str, is_water: bool = False) -> None:
        self.hass = hass
        self.device_id = device_id
        self.name = name
        self.is_water = is_water
        self._scale = SCALES.get(sku, 1)  # 1: already in Wh or mL
        self._divisor = ML_PER_M3 if is_water else WH_PER_KWH
        self._base_id = f"{DOMAIN}:{'water' if is_water else 'energy'}_{device_id}"
        self._asked: dict[str, datetime] = {}  # last period requested from the daily / monthly list
        self._problems: dict[str, str] = {}
        self._started = False  # becomes True after the first update since startup
        self._values: dict[str, Any] = {}
        # Loaded by the last update: all the months, and the hours and days from _since on
        self._tables = Tables()
        self._since = _EPOCH

    # -- public --------------------------------------------------------------

    async def async_update(self, client: Any) -> dict[str, Any]:
        """Fetch what is missing, store it, check it, and return the current values."""
        fetched = parse_history(await client.async_get_device_hourly_stats(self.device_id, False), self._scale)
        if not fetched:
            _LOGGER.debug("%s: no hourly records returned", self.name)
            return self._values

        months = await self._read("months", "mean", _EPOCH)
        latest = max(fetched)
        last_month = month_of(month_of(latest) - DAY)
        since = last_month  # the hours and days are loaded from here on
        tables = Tables(await self._read("hours", "mean", since), await self._read("days", "mean", since), months)

        new = Tables(hours=changes(tables.hours, fetched))
        tables.hours |= new.hours

        # The daily and monthly lists are fetched at startup, then only when our tables lack
        # yesterday or last month (in UTC, as seen from the latest hour, not from the clock)
        yesterday = day_of(latest) - DAY
        daily, monthly = await asyncio.gather(
            self._async_fetch(client.async_get_device_daily_stats, "days", tables.days, yesterday),
            self._async_fetch(client.async_get_device_monthly_stats, "months", tables.months, last_month),
        )
        new.days = changes(tables.days, daily)
        tables.days |= new.days
        new.months = changes(tables.months, monthly)
        tables.months |= new.months

        # Older periods arrived (first run, long outage): work from there instead
        oldest = month_of(min([*new.hours, *new.days, *new.months], default=latest))
        if oldest < since:
            since = oldest
            tables.hours = await self._read("hours", "mean", since) | tables.hours
            tables.days = await self._read("days", "mean", since) | tables.days

        for table in ("hours", "days", "months"):
            self._write(table, getattr(new, table))
        self._check(tables, new)
        self._started = True
        self._tables, self._since = tables, since
        await self._async_update_line()
        self._values = await self._async_compute_values(latest)
        _LOGGER.debug(
            "%s (%s): latest hour %s, new or changed rows: %s hours, %s days, %s months; values: %s",
            self.name,
            self.device_id,
            latest,
            len(new.hours),
            len(new.days),
            len(new.months),
            self._values,
        )
        return self._values

    async def async_usage(self, start: datetime, end: datetime | None = None) -> int | None:
        """Return the usage between two times (end: the latest hour by default).

        Return None if our records have no cut at one of the two times: the exact amount can't be
        known, and we don't estimate it.
        """
        if not self._tables.hours:
            return None
        # Records start on whole hours: in a time zone with half hours, use the hour before
        start = dt_util.as_utc(start).replace(minute=0, second=0, microsecond=0)
        if end is None:
            end = max(self._tables.hours) + HOUR
        end = dt_util.as_utc(end).replace(minute=0, second=0, microsecond=0)
        # Nothing was recorded before the first record
        start = max(start, min([*self._tables.months, *self._tables.days, *self._tables.hours]))

        tables = await self._async_tables_for(start, end)
        for t in (start, end):
            is_cut = (
                t == month_of(t)
                or (t == day_of(t) and (t in tables.days or t - DAY in tables.days))
                or t in tables.hours
                or t - HOUR in tables.hours
            )
            if not is_cut:
                return None
        return usage(tables, start, end)

    # -- values --------------------------------------------------------------

    async def _async_tables_for(self, start: datetime, end: datetime) -> Tables:
        """Return the tables needed for a usage: read the old days and hours only where they are used."""
        tables = Tables(dict(self._tables.hours), dict(self._tables.days), self._tables.months)
        month = month_of(start)
        while month < min(self._since, end):
            following = next_month(month)
            if month < start or following > end or month not in tables.months:
                tables.hours |= await self._read("hours", "mean", month, following)
                tables.days |= await self._read("days", "mean", month, following)
            month = following
        return tables

    async def _async_update_line(self) -> None:
        """Copy the hours to the line, and rewrite its running sum from the first difference."""
        stored_state = await self._read("line", "state", self._since)
        stored_sum = await self._read("line", "sum", self._since)
        total = await self._async_stored_sum(self._since)

        # Hours stored by a former version, which our table doesn't have, are kept
        line = dict(sorted((stored_state | {h: v for h, v in self._tables.hours.items() if h >= self._since}).items()))
        rows: list[StatisticData] = []
        for start, value in line.items():
            total += value
            if rows or stored_state.get(start) != value or stored_sum.get(start) != total:
                rows.append(StatisticData(start=start, state=value / self._divisor, sum=total / self._divisor))
        if rows:
            async_add_external_statistics(self.hass, self._metadata("line"), rows)

    async def _async_compute_values(self, latest: datetime) -> dict[str, Any]:
        """Compute the values we report. Periods are local, and end at the latest hour."""
        day = dt_util.start_of_local_day(dt_util.as_local(latest))  # of the records, not of the clock
        month = dt_util.start_of_local_day(day.replace(day=1))
        year = dt_util.start_of_local_day(day.replace(month=1, day=1))

        # Before we recorded hours, there is no cut at local midnight. For a month or a year, the
        # UTC start is close enough (a few hours). For a day it isn't: the value is then unknown.
        today = await self.async_usage(day)
        this_month = await self.async_usage(month)
        if this_month is None:
            this_month = await self.async_usage(datetime(month.year, month.month, 1, tzinfo=UTC))
        this_year = await self.async_usage(year)
        if this_year is None:
            this_year = await self.async_usage(datetime(year.year, 1, 1, tzinfo=UTC))
        usages = {
            "hourly_usage": self._tables.hours[latest],
            "daily_usage": today,
            "monthly_usage": this_month,
            "yearly_usage": this_year,
            "total_usage": await self.async_usage(_EPOCH),
        }
        # The names the devices read today, in kWh or m³
        kilo = {name: None if value is None else value / self._divisor for name, value in usages.items()}
        return {
            "marker": latest.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
            **usages,
            "hour_kwh": kilo["hourly_usage"],
            "today_kwh": kilo["daily_usage"],
            "month_kwh": kilo["monthly_usage"],
            "hourly_kwh_count": kilo["daily_usage"],
            "daily_kwh_count": kilo["monthly_usage"],
            "monthly_kwh_count": kilo["yearly_usage"],
            "total_kwh_count": kilo["total_usage"],
        }

    # -- checks --------------------------------------------------------------

    def _check(self, tables: Tables, new: Tables) -> None:
        """Compare finished periods with their parts, and report contradictions."""
        if self._started:
            days: Iterable[datetime] = new.days.keys() | {day_of(h) for h in new.hours}
            months: Iterable[datetime] = new.months.keys() | {month_of(d) for d in new.days}
        else:  # first update since startup: check all that is loaded
            days, months = tables.days, tables.months

        for kind, periods, totals, parts_of, parts in (
            ("day", days, tables.days, hours_of, tables.hours),
            ("month", months, tables.months, days_of, tables.days),
        ):
            for start in sorted(periods):
                if start not in totals:
                    continue
                key = f"{kind} {start:%Y-%m-%d}"
                subtotal = mismatch(totals[start], parts_of(start), parts)
                if subtotal is None:
                    self._problems.pop(key, None)
                elif key not in self._problems:
                    unit = "mL" if self.is_water else "Wh"
                    self._problems[key] = f"{key}: {totals[start]} {unit}, sum of its parts: {subtotal} {unit}"
                    _LOGGER.error("%s (%s): records disagree, %s", self.name, self.device_id, self._problems[key])

        issue_id = f"records_mismatch_{self.device_id}"
        if self._problems:
            async_create_issue(
                self.hass,
                DOMAIN,
                issue_id,
                is_fixable=False,
                severity=IssueSeverity.WARNING,
                translation_key="records_mismatch",
                translation_placeholders={"device": self.name, "details": "\n".join(self._problems.values())},
            )
        else:
            async_delete_issue(self.hass, DOMAIN, issue_id)

    # -- Neviweb -------------------------------------------------------------

    async def _async_fetch(self, fetch: Any, table: str, known: Table, wanted: datetime) -> Table:
        """Fetch the daily or monthly list at startup, or if the wanted period is not known.

        Once answered, don't ask again for the same period.
        """
        if (self._started and wanted in known) or self._asked.get(table) == wanted:
            return {}
        try:
            history = await fetch(self.device_id, False)
        except Exception as err:  # noqa: BLE001 - the hours must be stored anyway; retried next hour
            _LOGGER.warning("%s: could not get its %s: %s", self.name, table, err)
            return {}
        records = parse_history(history, self._scale)
        if records:
            self._asked[table] = wanted
        return finished(records)

    # -- Home Assistant statistics -------------------------------------------

    def _statistic_id(self, table: str) -> str:
        return self._base_id if table == "line" else f"{self._base_id}_{table}"

    def _metadata(self, table: str) -> StatisticMetaData:
        is_line = table == "line"
        if is_line:  # already exists in kWh or m³ on some systems: its unit must not change
            name = f"{self.name} {'Water' if self.is_water else 'Energy'}"
            unit: str | None = UnitOfVolume.CUBIC_METERS if self.is_water else UnitOfEnergy.KILO_WATT_HOUR
            unit_class = "volume" if self.is_water else "energy"
        else:
            # Without a declared unit, so that the Energy dashboard doesn't offer the tables
            name = f"{self.name} (Neviweb {table}, {'mL' if self.is_water else 'Wh'})"
            unit = unit_class = None
        return StatisticMetaData(
            # HA only returns the columns of the declared types: the mean for the tables
            mean_type=StatisticMeanType.NONE if is_line else StatisticMeanType.ARITHMETIC,
            has_sum=is_line,
            name=name,
            source=DOMAIN,
            statistic_id=self._statistic_id(table),
            unit_class=unit_class,
            unit_of_measurement=unit,
        )

    def _write(self, table: str, rows: Table) -> None:
        if rows:
            data = [StatisticData(start=start, mean=value) for start, value in sorted(rows.items())]
            async_add_external_statistics(self.hass, self._metadata(table), data)

    async def _read(
        self, table: str, column: Literal["mean", "state", "sum"], start: datetime, end: datetime | None = None
    ) -> Table:
        """Return {start: usage} of the stored rows in a period."""
        statistic_id = self._statistic_id(table)
        units: dict[str, str] = (
            {"volume": UnitOfVolume.MILLILITERS} if self.is_water else {"energy": UnitOfEnergy.WATT_HOUR}
        )
        result = await get_instance(self.hass).async_add_executor_job(
            statistics_during_period, self.hass, start, end, {statistic_id}, "hour", units, {column}
        )
        return {
            datetime.fromtimestamp(row["start"], UTC): round(value)
            for row in result.get(statistic_id, [])
            if (value := row.get(column)) is not None
        }

    async def _async_stored_sum(self, t: datetime) -> int:
        """Return the running sum stored in the line at time t."""
        for start in (t - 62 * DAY, _EPOCH):
            if rows := await self._read("line", "sum", start, t):
                return rows[max(rows)]
        return 0
