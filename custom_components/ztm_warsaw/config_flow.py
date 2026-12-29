"""Configure lines, stops and vehicle tracking without credentials."""

import logging
from collections.abc import Mapping
from typing import Any

import voluptuous as vol

from types import MappingProxyType

from homeassistant import config_entries
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlowResult,
    ConfigSubentry,
    ConfigSubentryData,
    ConfigSubentryFlow,
    SubentryFlowResult,
)
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    BooleanSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from . import const
from .picker import Picker, configured, stop_data
from .transitous import TransitousError
from .entries import SUBENTRY_STOP, walking_minutes_of, is_line_entry, line_of
from .const import (
    CONF_API_KEY,
    CONF_BUSSTOP_ID,
    CONF_BUSSTOP_NR,
    CONF_DEPARTURES,
    CONF_LINE,
    CONF_WALKING_TIME,
    DOMAIN,
    MAX_WALKING_TIME,
    NEXT_DEPARTURES,
)

_LOGGER = logging.getLogger(__name__)


def _form(fields: dict[Any, Any]) -> Any:
    """The schema of a form (Home Assistant 2026.10 types a form's schema for another schema library, hence ``Any``)."""
    return vol.Schema(fields)


CONF_STOP = "stop"  # the form fields of the setup dialog that are not stored: the stop picked, what to search for, the pole picked, "I know the numbers"
CONF_QUERY = "query"


def line_order(line: str) -> tuple[int, int, str]:
    """How a person reads a list of lines: the numbers first, then the letters (N31, S4)."""
    return (0, int(line), line) if line.isdigit() else (1, 0, line)


def _select(options: list[SelectOptionDict]) -> Any:
    """A list to pick from (Home Assistant draws the choices as rows)."""
    return SelectSelector(SelectSelectorConfig(options=options, mode=SelectSelectorMode.LIST))


class TransitousSteps:
    """Shared UI for a new line, adding a stop and repairing a missing location."""

    def _begin_search(
        self, fixed_line: str | None = None, repair: ConfigSubentry | None = None, walking_minutes: int = 0,
    ) -> Any:
        """A remap keeps the entry, subentry and registry identities intact."""
        self._selection = Picker()
        self._fixed_line = fixed_line
        self._repair = repair
        saved = repair.data.get("transitous") if repair else None
        name = saved.get("Stop, Name") if isinstance(saved, Mapping) else None
        self._query = name if isinstance(name, str) else ""
        self._pending_walk = walking_minutes
        return self._search_form()

    def _search_form(self, error: str | None = None) -> Any:
        """Search by public stop name without requesting credentials."""
        flow: Any = self
        field = vol.Required(CONF_QUERY, description={"suggested_value": self._query})
        return flow.async_show_form(
            step_id="search", data_schema=_form({field: str}),
            errors={"base": error} if error else {},
        )

    async def async_step_search(self, user_input: dict[str, Any] | None = None) -> Any:
        """A failed request and a search with no matches have different messages."""
        if user_input is None:
            return self._search_form()
        flow: Any = self
        self._query = user_input[CONF_QUERY].strip()
        try:
            await self._selection.search(flow.hass, self._query)
        except TransitousError as err:
            _LOGGER.debug("Could not search for stops in Transitous during setup: %s", err)
            return self._search_form("transitous_unavailable")
        if not self._selection.choices and not self._selection.groups:
            return self._search_form("no_stop_found")
        return self._boarding_form()

    def _boarding_form(self, error: str | None = None) -> Any:
        """Require an explicit choice even when the geocoder has a single suggestion."""
        flow: Any = self
        choices = [SelectOptionDict(value=label, label=label) for label in (*self._selection.groups, *self._selection.choices)]
        return flow.async_show_form(
            step_id="boarding", data_schema=_form({vol.Required(CONF_STOP): _select(choices)}),
            errors={"base": error} if error else {},
        )

    async def async_step_boarding(self, user_input: dict[str, Any] | None = None) -> Any:
        """Check the precise pole and require service for an existing line."""
        if user_input is None:
            return self._boarding_form()
        flow: Any = self
        try:
            label = user_input[CONF_STOP]
            if label in self._selection.groups:
                self._selection.expand(label)
                if not self._selection.choices:
                    return self._search_form("no_stop_found")
                return self._boarding_form()
            await self._selection.select(flow.hass, label)
        except TransitousError as err:
            _LOGGER.debug("Could not load boarding places and routes in Transitous during setup: %s", err)
            return self._boarding_form("transitous_unavailable")
        routes = self._available_routes()
        if not routes:
            return self._boarding_form("no_match")
        if self._fixed_line and len(routes) == 1:
            return self._save_place(next(iter(routes)))
        return await self.async_step_route()

    def _available_routes(self) -> dict[str, str]:
        """Keep the original line code when adding or remapping a stop."""
        return {key: label for key, label in self._selection.lines.items()
                if not self._fixed_line or self._selection.routes[key][0] == self._fixed_line}

    async def async_step_route(self, user_input: dict[str, Any] | None = None) -> Any:
        """Show only lines at the chosen pole, with a destination to recognise the direction."""
        flow: Any = self
        if user_input is not None:
            choice = user_input[CONF_LINE]
            previous = self._selection.routes.get(choice)
            try:
                await self._selection.refresh(flow.hass)
            except TransitousError as err:
                _LOGGER.debug("Could not verify the selected route in Transitous during setup: %s", err)
                return self._boarding_form("transitous_unavailable")
            if self._selection.routes.get(choice) != previous:
                return self._boarding_form("no_match")
            return self._save_place(choice)
        lines = self._available_routes()
        options = [SelectOptionDict(value=k, label=lines[k]) for k in sorted(lines, key=lambda k: line_order(self._selection.routes[k][0]))]
        return flow.async_show_form(step_id="route", data_schema=_form({vol.Required(CONF_LINE): _select(options)}))

    def _save_place(self, choice: str) -> Any:
        """Attach a stop to the right line in one synchronous operation after validation."""
        flow: Any = self
        stop = self._selection.stop
        if stop is None or choice not in self._available_routes():
            return self._boarding_form("no_match")
        line, operator = self._selection.routes[choice]
        data = stop_data(stop, line, operator)
        existing = flow._get_entry() if self._fixed_line else flow._entry_of_line(line)
        if existing and configured(existing, stop, self._repair.subentry_id if self._repair else None, operator):
            return flow.async_abort(reason="already_configured")
        if self._repair:
            if self._repair.data.get(CONF_BUSSTOP_NR) != stop.pole and stop.pole != "00":
                return self._boarding_form("wrong_pole")
            updated = {**self._repair.data, CONF_WALKING_TIME: self._pending_walk, "transitous": data["transitous"]}
            return flow.async_update_and_abort(existing, self._repair, data=updated)
        title = f"{stop.name} {stop.pole}" if stop.pole != "00" else stop.name
        uid = _stop_unique_id(data[CONF_BUSSTOP_ID], stop.pole)
        if self._fixed_line:
            return flow.async_create_entry(title=title, data=data, unique_id=uid)
        sub = ConfigSubentryData(subentry_type=SUBENTRY_STOP, title=title, data=data, unique_id=uid)
        if existing:
            flow.hass.config_entries.async_add_subentry(existing, _subentry(sub))
            return flow.async_abort(reason="stop_added_transitous")
        return flow.async_create_entry(
            title=f"Line {line}", subentries=[sub],
            data={CONF_LINE: line, CONF_API_KEY: "", CONF_DEPARTURES: NEXT_DEPARTURES, "provider": "transitous"},
        )


class ZtmWarsawConfigFlow(TransitousSteps, config_entries.ConfigFlow, domain=DOMAIN):  # type: ignore[call-arg,unused-ignore]
    """The dialog that adds a line (or, for a line that is set up, one more stop of it)."""

    VERSION = 2  # a line with its stops as subentries; a version 1 entry (one stop) is converted into a line at startup (migration.py)

    def _entry_of_line(self, line: str) -> ConfigEntry | None:
        """The line entry that already runs this line, if any: a new stop of the line goes into it."""
        return next((e for e in self._async_current_entries() if is_line_entry(e) and line_of(e) == line), None)

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Find a boarding place in Transitous."""
        return self._begin_search()  # type: ignore[no-any-return]

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        """Dismiss an authentication request left over after upgrade."""
        return self.async_abort(reason="reauth_successful")

    async def async_step_reconfigure(self, user_input: dict[str, str] | None = None) -> ConfigFlowResult:
        """Direct line edits to the stop subentries."""
        return self.async_abort(reason="manage_stops")

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> "ZtmWarsawOptionsFlow":
        """Home Assistant asks for the *Configure* dialog of an entry here."""
        return ZtmWarsawOptionsFlow(config_entry)

    @classmethod
    @callback
    def async_get_supported_subentry_types(cls, config_entry: ConfigEntry) -> dict[str, type[ConfigSubentryFlow]]:
        """The subentry dialogs of an entry: *Add stop* on a line; an entry of 1.1.x (one stop) has no stops to add."""
        # Only a line has stops to add; an entry of 1.1.x is one stop and has no "Add stop".
        return {SUBENTRY_STOP: ZtmStopSubentryFlow} if is_line_entry(config_entry) else {}


def _subentry(stop: ConfigSubentryData) -> ConfigSubentry:
    """The ``ConfigSubentry`` of a stop from its description (the dialog creates the entry with the description, an added stop needs the object)."""
    return ConfigSubentry(
        subentry_type=stop["subentry_type"],
        title=stop["title"],
        data=MappingProxyType(stop["data"]),
        unique_id=stop.get("unique_id"),
    )


def _stop_unique_id(stop_id: str | int, stop_nr: str) -> str:
    """The unique ID of a stop's subentry: ``<stop id>_<pole number>``, which is also what makes a stop impossible to add twice."""
    return f"{stop_id}_{stop_nr}"


class ZtmWarsawOptionsFlow(config_entries.OptionsFlow):
    """Configure vehicle visibility and distance independently."""

    def __init__(self, config_entry: ConfigEntry) -> None:
        """Keep the line being configured."""
        self._config_entry = config_entry

    async def async_step_init(self, user_input: dict[str, str] | None = None) -> ConfigFlowResult:
        """Open GPS preferences."""
        return await self.async_step_gps(user_input)

    async def async_step_gps(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Opt into either GPS consumer for this line without touching unrelated options."""
        options = dict(self._config_entry.options)
        keys = (const.CONF_GPS_MAP, const.CONF_GPS_DISTANCE)
        if user_input is not None:
            options.update({key: user_input[key] for key in keys})
            return self.async_create_entry(title="", data=options)
        fields = {vol.Required(key, default=bool(options.get(key))): BooleanSelector() for key in keys}
        return self.async_show_form(step_id="gps", data_schema=_form(fields))


class ZtmStopSubentryFlow(TransitousSteps, ConfigSubentryFlow):
    """Add or remap a stop on an existing line."""

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        """*Reconfigure* on a stop: how many minutes it takes to walk to it. The sensor of the stop then skips the departures
        that are sooner than that (they cannot be caught); 0 is no walking time, the default."""
        entry = self._get_entry()
        subentry = self._get_reconfigure_subentry()
        if user_input and user_input.get("remap"):
            return self._begin_search(line_of(entry), subentry, int(user_input[CONF_WALKING_TIME]))  # type: ignore[no-any-return]
        if user_input is not None:
            data = {**subentry.data, CONF_WALKING_TIME: int(user_input[CONF_WALKING_TIME])}
            return self.async_update_and_abort(entry, subentry, data=data)
        schema = _form(
            {
                vol.Optional("remap", default=False): bool,
                vol.Required(CONF_WALKING_TIME, default=walking_minutes_of(subentry.data)): NumberSelector(
                    NumberSelectorConfig(
                        min=0, max=MAX_WALKING_TIME, step=1, unit_of_measurement="min", mode=NumberSelectorMode.BOX
                    )
                )
            }
        )
        return self.async_show_form(step_id="reconfigure", data_schema=schema, description_placeholders={"stop": subentry.title})

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        """Search for stops served by this line."""
        return self._begin_search(line_of(self._get_entry()))  # type: ignore[no-any-return]
