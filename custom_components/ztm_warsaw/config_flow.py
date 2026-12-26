"""The dialogs of the integration: adding a line and its first stop, adding another stop, changing the key.

Every key typed here is checked with the City before anything is saved, and a key is never logged or put into an
error. ``ZtmWarsawConfigFlow`` creates a line entry (or adds a stop to the one that exists), ``ZtmStopSubentryFlow``
is *Add stop* on an entry, ``ZtmWarsawOptionsFlow`` is *Configure* (a new key for the whole line), and the reauth
step asks for a new key when the City rejects the old one.
"""

import asyncio
from itertools import islice
import logging
import re
from collections.abc import Mapping
from typing import Any

import voluptuous as vol

from types import MappingProxyType

from homeassistant import config_entries
from homeassistant.exceptions import HomeAssistantError
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlowResult,
    ConfigSubentry,
    ConfigSubentryData,
    ConfigSubentryFlow,
    SubentryFlowResult,
)
from homeassistant.core import DOMAIN as HOMEASSISTANT_DOMAIN, HomeAssistant, callback
from homeassistant.helpers import issue_registry as ir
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
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from . import const
from .picker import Picker, configured, stop_data
from .transitous import TransitousError
from .client import SEARCH_LIMIT, StopCatalogue, ZTMApiError, ZTMAuthError, ZTMStopClient, key_kind, user_agent
from .entries import SUBENTRY_STOP, walking_minutes_of, entry_api_key, is_line_entry, line_of, stop_keys, stop_units
from .const import (
    CONF_API_KEY,
    CONF_BUSSTOP_ID,
    CONF_BUSSTOP_NR,
    CONF_DEPARTURES,
    CONF_LINE,
    CONF_WALKING_TIME,
    CONF_SHOW_VEHICLES,
    DOMAIN,
    KEY_PORTAL_URL,
    MAX_WALKING_TIME,
    NEXT_DEPARTURES,
    legacy_api_retired,
)

_LOGGER = logging.getLogger(__name__)

class KeyWorks(ValueError):
    """The City accepted the key and answered, but not with something to show (the line is not in its list, an empty
    timetable). Setup refuses it like any other ValueError; a reauth only wants to know that the key works."""

def _form(fields: dict[Any, Any]) -> Any:
    """The schema of a form (Home Assistant 2026.10 types a form's schema for another schema library, hence ``Any``)."""
    return vol.Schema(fields)


CONF_STOP = "stop"  # the form fields of the setup dialog that are not stored: the stop picked, what to search for, the pole picked, "I know the numbers"
CONF_QUERY = "query"
CONF_POLE = "pole"
CONF_MANUAL = "manual"


async def _client_for_catalogue(
    hass: HomeAssistant, key: str, stop_id: str = "0", stop_nr: str = "0", line: str = "0"
) -> tuple[ZTMStopClient, StopCatalogue]:
    """A client with this key (any stop: the catalogue and the list of lines at a pole need none) and the catalogue every entry shares."""
    catalogue: StopCatalogue = hass.data.setdefault(f"{DOMAIN}_catalogue", StopCatalogue())
    client = ZTMStopClient(async_get_clientsession(hass), key, stop_id, stop_nr, line, user_agent=await user_agent(hass), catalogue=catalogue)
    return client, catalogue


async def lines_at(hass: HomeAssistant, key: str, stop_id: str, stop_nr: str) -> list[str] | None:
    """The lines that stop at this pole today, in the order a person reads them (numbers first); None when the City did not say.
    A rejected key is raised as ``ZTMAuthError``."""
    client, _ = await _client_for_catalogue(hass, key, stop_id, stop_nr)
    try:
        lines = await client.get_lines()
    except ZTMAuthError:
        raise
    except ZTMApiError:
        return None
    if lines is None:
        return None
    return sorted(set(lines), key=line_order)


def line_order(line: str) -> tuple[int, int, str]:
    """How a person reads a list of lines: the numbers first, then the letters (N31, S4)."""
    return (0, int(line), line) if line.isdigit() else (1, 0, line)


async def search_poles(hass: HomeAssistant, key: str, query: str) -> tuple[bool | None, list[dict[str, Any]]]:
    """``(readable, poles)`` for what the user typed: see ``StopCatalogue.search``."""
    client, catalogue = await _client_for_catalogue(hass, key)
    return await catalogue.search(client, query)


def stops_of(poles: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    """The poles found, grouped by the stop they belong to (``{stop ID: its poles}``), in the order they were found."""
    stops: dict[str, list[dict[str, Any]]] = {}
    for pole in poles:
        stops.setdefault(pole["stop_id"], []).append(pole)
    return stops


def stop_options(stops: dict[str, list[dict[str, Any]]]) -> list[SelectOptionDict]:
    """The choices of the stop step: "Rondo Daszyńskiego (7009)"."""
    return [SelectOptionDict(value=stop_id, label=f"{poles[0]['name']} ({stop_id})") for stop_id, poles in stops.items()]


async def lines_by_pole(hass: HomeAssistant, key: str, poles: list[dict[str, Any]]) -> dict[str, list[str] | None]:
    """``{pole number: the lines that stop there today}`` for the poles of one stop (None for a pole the City did not answer for).
    A rejected key is raised as ``ZTMAuthError``."""
    answers = await asyncio.gather(*(lines_at(hass, key, p["stop_id"], p["stop_nr"]) for p in poles))
    return {p["stop_nr"]: lines for p, lines in zip(poles, answers, strict=True)}


async def direction_of(hass: HomeAssistant, key: str, pole: dict[str, Any], line: str) -> str:
    """Where this line goes from the pole, as the City's timetable says ("Dworzec Centralny"); what the catalogue says about the
    pole when the timetable cannot be read (a token's catalogue says nothing), and empty when neither does."""
    client, _ = await _client_for_catalogue(hass, key, pole["stop_id"], pole["stop_nr"], line)
    try:
        data = await client.get(fetch_stop_name=False)
    except ZTMAuthError:
        raise
    except ZTMApiError:
        data = None
    heading = next((d.kierunek for d in data.departures if d.kierunek and d.kierunek != "unknown"), "") if data else ""
    return heading or str(pole.get("direction") or "")


async def pole_directions(
    hass: HomeAssistant, key: str, poles: list[dict[str, Any]], lines: dict[str, list[str] | None]
) -> list[dict[str, Any]]:
    """The poles of a stop that have lines, each with where it goes: the City's catalogue has no direction, but its timetable
    says where each departure heads, so the poles are asked about their first two lines and the places are joined
    ("Rechniewskiego, Dworzec Centralny"). A rejected key is raised as ``ZTMAuthError``."""

    async def hint(pole: dict[str, Any]) -> str:
        """Where the first lines of this pole head."""
        heads: list[str] = []
        for line in islice(lines.get(pole["stop_nr"]) or [], 2):
            head = await direction_of(hass, key, pole, line)
            if head and head not in heads:
                heads.append(head)
        return ", ".join(heads)

    serving = [p for p in poles if lines.get(p["stop_nr"])]
    hints = await asyncio.gather(*(hint(p) for p in serving))
    return [{**p, "direction": h or p["direction"]} for p, h in zip(serving, hints, strict=True)]


async def poles_for_line(hass: HomeAssistant, key: str, poles: list[dict[str, Any]], line: str) -> list[dict[str, Any]] | None:
    """Which of the poles of a stop the line serves, each with the direction it goes from there (the step that picks the pole);
    None when the City did not say what stops at any of them (an outage is not "the line does not serve this stop").
    A rejected key is raised as ``ZTMAuthError``."""
    lines = await lines_by_pole(hass, key, poles)
    if poles and all(known is None for known in lines.values()):
        return None
    serving = [p for p in poles if line in (lines[p["stop_nr"]] or [])]
    headings = await asyncio.gather(*(direction_of(hass, key, p, line) for p in serving))
    return [{**p, "direction": heading} for p, heading in zip(serving, headings, strict=True)]


def pole_options(poles: list[dict[str, Any]]) -> list[SelectOptionDict]:
    """The choices of the pole step: "Rondo Daszyńskiego 01 → Dworzec Centralny" (the arrow and the numbers are the same in every language)."""
    return [
        SelectOptionDict(
            value=f"{p['stop_id']}/{p['stop_nr']}",
            label=f"{p['name']} {p['stop_nr']}" + (f" → {p['direction']}" if p["direction"] else "") + f" ({p['stop_id']}/{p['stop_nr']})",
        )
        for p in poles
    ]


def _select(options: list[SelectOptionDict]) -> Any:
    """A list to pick from (Home Assistant draws the choices as rows)."""
    return SelectSelector(SelectSelectorConfig(options=options, mode=SelectSelectorMode.LIST))


async def _check_lines(client: ZTMStopClient, line: str) -> None:
    """The line must stop at the pole. When the request fails on the new API (which answers every rejected request
    alike) the catalogue tells a stop that does not exist from a service that is down."""
    try:
        lines = await client.get_lines()
    except ZTMAuthError:
        raise
    except ZTMApiError:
        raise ValueError("line_not_found") from None
    if lines is None:
        known = await client.stop_in_catalogue() if client.uses_token else True
        if known is None:
            raise ValueError("invalid_token_or_unavailable")
        raise ValueError("line_not_found" if known is False else "api_connection_error")
    if line not in lines:
        raise KeyWorks("line_not_found")


async def _check_timetable(client: ZTMStopClient) -> None:
    """The timetable must come back with departures: ``ValueError`` for the error key to show, ``KeyWorks`` when the City
    accepted the key but the line has no departures today. A rejected key is passed on as ``ZTMAuthError``.
    """
    try:
        data = await client.get(fetch_stop_name=False)
    except ZTMAuthError:
        raise
    except ZTMApiError:
        raise ValueError("no_valid_times") from None
    if data is None:
        raise ValueError("api_connection_error")
    if not data.departures:
        raise KeyWorks("no_departures")


async def validate_input(hass: HomeAssistant, api_key: str, stop_id: str | int, stop_nr: str, line: str) -> None:
    """Check the input against the City of Warsaw API with the client the sensor uses. Raises ValueError(<error key>).

    A key that is neither a UUID (old API) nor a token (new API) is refused before anything is sent.
    """
    if key_kind(api_key) is None:
        raise ValueError("invalid_api_key")
    if key_kind(api_key) == "legacy" and legacy_api_retired():
        raise ValueError("old_api_retired")  # the City's old API is gone: only a token can be used
    client = ZTMStopClient(
        async_get_clientsession(hass), api_key, str(stop_id), stop_nr, line, user_agent=await user_agent(hass)
    )
    try:
        await _check_lines(client, line)
        await _check_timetable(client)
    except ZTMAuthError:
        raise ValueError("invalid_api_key") from None


async def error_for(hass: HomeAssistant, user_input: Mapping[str, Any], *, check_stop_number: bool = True) -> tuple[str | None, bool]:
    """``(error key, key works)`` for this input: the error is None when it is valid, and ``key works`` says that an
    error still proves the City accepted the key (the line does not run today, say). Logs what went wrong, never the key."""
    if check_stop_number and not re.fullmatch(r"\d{2}", user_input[CONF_BUSSTOP_NR], re.ASCII):
        return "invalid_stop_number", False
    unexpected = None
    key_works = False
    try:
        await validate_input(
            hass,
            user_input[CONF_API_KEY],
            user_input[CONF_BUSSTOP_ID],
            user_input[CONF_BUSSTOP_NR],
            user_input[CONF_LINE],
        )
        return None, True
    except ValueError as err:
        key = str(err)
        key_works = isinstance(err, KeyWorks)
    except Exception as err:
        # Only the class: the text or the traceback of an unexpected error can carry the URL, and the key.
        unexpected, key = type(err).__name__, "unknown"
    if unexpected:
        _LOGGER.error("Unexpected error during validation: %s", unexpected)
    else:
        _LOGGER.warning("Validation error: %s", key)
    return key, key_works


CONF_ALL_LINES = "all_lines"  # the checkbox of the paste step: use the token for every line that still has an old key
CONF_TOKEN = "token"  # the field of the step that picks one of several tokens (the number of the token in the list shown)


def line_label(entry: ConfigEntry) -> str:
    """The line of the entry whose key is replaced, for the texts of the dialogs."""
    units = stop_units(entry)
    return line_of(entry) or (units[0].line if units else "")


def _other_entries(hass: HomeAssistant, entry: ConfigEntry) -> list[ConfigEntry]:
    """The other entries of the integration, whose key can be read."""
    return [e for e in hass.config_entries.async_entries(DOMAIN) if e.entry_id != entry.entry_id and entry_api_key(e)]


def _tokens_of(entries: list[ConfigEntry]) -> list[tuple[str, list[str]]]:
    """The different tokens these entries have, each with the lines that use it, in the order they are met
    (a token is the account's: one serves every line, but there may be more than one account's)."""
    found: dict[str, list[str]] = {}
    for other in entries:
        key = entry_api_key(other) or ""
        if key_kind(key) == "token":
            found.setdefault(key, []).append(line_label(other))
    return [(key, list(dict.fromkeys(line for line in lines if line))) for key, lines in found.items()]


def tokens_of_others(hass: HomeAssistant, entry: ConfigEntry) -> list[tuple[str, list[str]]]:
    """The different tokens the other entries of the integration have, each with the lines that use it."""
    return _tokens_of(_other_entries(hass, entry))


def tokens_in_use(hass: HomeAssistant) -> list[tuple[str, list[str]]]:
    """The different tokens the lines already set up have, each with the lines that use it."""
    return _tokens_of([e for e in hass.config_entries.async_entries(DOMAIN) if entry_api_key(e)])


def legacy_others(hass: HomeAssistant, entry: ConfigEntry) -> list[ConfigEntry]:
    """The other entries that still have an old key and could take a new token as well."""
    return [e for e in _other_entries(hass, entry) if key_kind(entry_api_key(e) or "") == "legacy" and key_can_change(e)]


def token_choices(tokens: list[tuple[str, list[str]]]) -> dict[str, str]:
    """The tokens to pick from, by their number: each is told by its last four characters and the lines that use it (never the whole token)."""
    return {str(n): f"…{key[-4:]}  ·  {', '.join(lines) or '-'}" for n, (key, lines) in enumerate(tokens)}


async def use_token(hass: HomeAssistant, entry: ConfigEntry, token: str) -> bool:
    """Give the entry a token another line has, when the City accepts it for this line (it is checked like a pasted one and never shown)."""
    error, works = await key_error(hass, entry, token)
    if error is not None and not works:
        return False
    save_key(hass, entry, token)
    await close_reauth(hass, entry)
    return True


async def give_to_other_lines(hass: HomeAssistant, entry: ConfigEntry, key: str) -> None:
    """Give the token to every other line that still has an old key, where the City accepts it for that line."""
    for other in legacy_others(hass, entry):
        error, works = await key_error(hass, other, key)
        if error is None or works:
            save_key(hass, other, key)
            await close_reauth(hass, other)


class KeyChoice:
    """What the dialogs that replace an old key share: the pick between several tokens another line has, and the use of the one picked.
    A dialog says which entry it changes (``_key_entry``) and how it ends (``_key_done``)."""

    hass: HomeAssistant

    def _key_entry(self) -> ConfigEntry:
        """The entry whose key is replaced."""
        raise NotImplementedError  # pragma: no cover - every dialog says which entry it changes

    def _key_done(self) -> Any:
        """End the dialog after the key was replaced."""
        raise NotImplementedError  # pragma: no cover - every dialog says how it ends

    def _key_menu(self, step_id: str, options: list[str], entry: ConfigEntry) -> ConfigFlowResult:
        """A menu of the ways to replace an old key (shown only when a token of another line could be reused)."""
        return self.async_show_menu(  # type: ignore[attr-defined,no-any-return]
            step_id=step_id, menu_options=options, description_placeholders={"line": line_label(entry), "portal": KEY_PORTAL_URL}
        )

    def _offers_reuse(self, entry: ConfigEntry) -> bool:
        """Whether the key is an old one and another line has a token that could replace it."""
        return key_kind(entry_api_key(entry) or "") == "legacy" and bool(tokens_of_others(self.hass, entry))

    def _all_lines_field(self, entry: ConfigEntry) -> dict[Any, Any]:
        """The checkbox that gives a pasted token to every line with an old key: asked only when there is another such line."""
        if key_kind(entry_api_key(entry) or "") == "legacy" and legacy_others(self.hass, entry):
            return {vol.Optional(CONF_ALL_LINES, default=True): bool}
        return {}

    async def _reuse_step(self, step_id: str, user_input: dict[str, Any] | None) -> Any:
        """Use the token another line has: at once when there is one, after a pick when there are several; aborts when the City does not
        accept it for this line (pasting another is still possible by opening the dialog again)."""
        entry = self._key_entry()
        tokens = tokens_of_others(self.hass, entry)
        if not tokens or not key_can_change(entry):
            return self.async_abort(reason="unknown")  # type: ignore[attr-defined]
        if len(tokens) == 1:
            return await self._use_token(entry, tokens[0][0])
        choices = token_choices(tokens)
        if user_input is not None and user_input.get(CONF_TOKEN) in choices:
            return await self._use_token(entry, tokens[int(user_input[CONF_TOKEN])][0])
        return self.async_show_form(  # type: ignore[attr-defined]
            step_id=step_id,
            data_schema=_form({vol.Required(CONF_TOKEN): vol.In(choices)}),
            description_placeholders={"line": line_label(entry)},
        )

    async def _use_token(self, entry: ConfigEntry, token: str) -> Any:
        """Replace the key with the token and end the dialog, or abort when the City refuses it for this line."""
        if not await use_token(self.hass, entry, token):
            return self.async_abort(reason="reuse_rejected")  # type: ignore[attr-defined]
        return self._key_done()

    async def _also_for_other_lines(self, entry: ConfigEntry, key: str, user_input: dict[str, Any]) -> None:
        """A token that was pasted goes to every other line with an old key too, when the box was ticked."""
        if user_input.get(CONF_ALL_LINES) and key_kind(key) == "token":
            await give_to_other_lines(self.hass, entry, key)


class TransitousSteps:
    """Shared UI for a new line, adding a stop and repairing a missing location."""

    def _begin_search(
        self, fixed_line: str | None = None, repair: ConfigSubentry | None = None, walking_minutes: int = 0,
    ) -> Any:
        """A remap keeps the entry, subentry and registry identities intact."""
        self._selection = Picker()
        self._fixed_line = fixed_line
        self._repair = repair
        self._pending_walk = walking_minutes
        return self._search_form()

    def _search_form(self, error: str | None = None) -> Any:
        """Search by public stop name without requesting credentials."""
        flow: Any = self
        return flow.async_show_form(
            step_id="search", data_schema=_form({vol.Required(CONF_QUERY): str}),
            errors={"base": error} if error else {},
        )

    async def async_step_search(self, user_input: dict[str, Any] | None = None) -> Any:
        """A failed request and a search with no matches have different messages."""
        if user_input is None:
            return self._search_form()
        flow: Any = self
        try:
            await self._selection.search(flow.hass, user_input[CONF_QUERY])
        except TransitousError:
            return self._search_form("transitous_unavailable")
        if not self._selection.choices:
            return self._search_form("no_stop_found")
        return self._boarding_form()

    def _boarding_form(self, error: str | None = None) -> Any:
        """Require an explicit choice even when the geocoder has a single suggestion."""
        flow: Any = self
        choices = [SelectOptionDict(value=label, label=label) for label in self._selection.choices]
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
            await self._selection.select(flow.hass, user_input[CONF_STOP])
        except TransitousError:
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
            except TransitousError:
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
                return self._boarding_form("no_match")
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


class ZtmWarsawConfigFlow(TransitousSteps, KeyChoice, config_entries.ConfigFlow, domain=DOMAIN):  # type: ignore[call-arg,unused-ignore]
    """The dialog that adds a line (or, for a line that is set up, one more stop of it)."""

    VERSION = 2  # a line with its stops as subentries; a version 1 entry (one stop) is converted into a line at startup (migration.py)

    async def _error_for(self, user_input: Mapping[str, Any], *, check_stop_number: bool = True) -> str | None:
        """The error key for this input, or None when it is valid (see ``error_for``).
        ``self.key_works`` tells afterwards whether the error still proves that the City accepted the key."""
        error, self.key_works = await error_for(self.hass, user_input, check_stop_number=check_stop_number)
        return error

    def _is_configured(self, key: tuple[str, str, str]) -> bool:
        """Whether a stop, pole and line is already run by an entry (a 1.1.x entry or a line); a second sensor for it could not exist."""
        return any(key in stop_keys(entry) for entry in self._async_current_entries())

    def _entry_of_line(self, line: str) -> ConfigEntry | None:
        """The line entry that already runs this line, if any: a new stop of the line goes into it."""
        return next((e for e in self._async_current_entries() if is_line_entry(e) and line_of(e) == line), None)

    def _create_or_add(self, user_input: dict[str, Any]) -> ConfigFlowResult:
        """The input is valid: a new line is an entry with this stop, a line that is set up gets one more stop."""
        stop = ConfigSubentryData(
            subentry_type=SUBENTRY_STOP,
            title=f"{user_input[CONF_BUSSTOP_ID]}/{user_input[CONF_BUSSTOP_NR]}",  # the stop's name replaces it once known
            data={CONF_BUSSTOP_ID: user_input[CONF_BUSSTOP_ID], CONF_BUSSTOP_NR: user_input[CONF_BUSSTOP_NR]},
            unique_id=_stop_unique_id(user_input[CONF_BUSSTOP_ID], user_input[CONF_BUSSTOP_NR]),
        )
        existing = self._entry_of_line(user_input[CONF_LINE])
        if existing is not None:  # the line is set up already: this is one more stop of it
            try:
                self.hass.config_entries.async_add_subentry(existing, _subentry(stop))
            except HomeAssistantError:  # another flow added the same stop while the City was being asked
                return self.async_abort(reason="already_configured")
            if self._show_vehicles and key_kind(entry_api_key(existing) or "") == "token":  # ticked for a line that is set up: honoured
                self.hass.config_entries.async_update_entry(existing, options={**existing.options, CONF_SHOW_VEHICLES: True})
            return self.async_abort(reason="stop_added")
        # The number of departures is no longer asked (3 are always listed); the key stays in the data as it was.
        return self.async_create_entry(
            title=f"Line {user_input[CONF_LINE]}",
            data={
                CONF_API_KEY: user_input[CONF_API_KEY],
                CONF_LINE: user_input[CONF_LINE],
                CONF_DEPARTURES: NEXT_DEPARTURES,
            },
            subentries=[stop],
            options={CONF_SHOW_VEHICLES: True} if self._show_vehicles else {},
        )

    def __init__(self) -> None:
        """What the steps of the dialog hand on to each other: the key, what was searched, the stops and poles found and the choices made."""
        self._key = ""
        self._line = ""
        self._query = ""
        self._tokens: list[tuple[str, list[str]]] = []
        self._offered: list[str] = []  # the tokens the choice screen showed, in that order
        self._found: list[dict[str, Any]] = []  # the poles the search found
        self._stop_poles: list[dict[str, Any]] = []  # the poles of the stop picked that have lines today, each with where it goes
        self._pole_lines: list[str] = []  # the lines of the pole picked
        self._pole: dict[str, Any] = {}
        self._lines_of: dict[str, list[str]] = {}  # the lines at each pole of the stop picked
        self._show_vehicles = False

    def _user_form(self, errors: dict[str, str] | None = None) -> ConfigFlowResult:
        """The form that asks for the key (pasted), or "I know the numbers"."""
        schema = _form({vol.Required(CONF_API_KEY, default=self._key): str, vol.Optional(CONF_MANUAL, default=False): bool})
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors or {})

    def _token_menu(self) -> ConfigFlowResult:
        """The first screen when a line is set up with a token already: use that token, or paste another. The tokens it stands for are
        remembered, so that a choice made later cannot mean a token that took their place."""
        self._offered = [key for key, _lines in self._tokens]
        return self.async_show_menu(
            step_id="user_existing",
            menu_options=["use_token", "paste_token"],
            description_placeholders={"tokens": "; ".join(token_choices(self._tokens).values())},
        )

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """The first screen: the key (or, when a token is in use already, the choice to use it or paste another). The stop is asked
        next; "I know the numbers" leads to the form of the numbers."""
        if const.TRANSITOUS_ONLY:
            return self._begin_search()  # type: ignore[no-any-return]
        self._tokens = tokens_in_use(self.hass)
        if user_input is None:
            return self._token_menu() if self._tokens else self._user_form()
        self._key = str(user_input.get(CONF_API_KEY, "")).strip()
        if key_kind(self._key) is None:
            return self._user_form({"base": "invalid_api_key"})
        if key_kind(self._key) == "legacy" and legacy_api_retired():
            return self._user_form({"base": "old_api_retired"})
        if user_input.get(CONF_MANUAL):
            return await self.async_step_manual()
        return self._stop_form()

    async def async_step_user_existing(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """The menu: use a token that is in use, or paste another."""
        return self._token_menu()

    async def async_step_paste_token(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """The menu's second choice: the form of the key (which is handled by the step ``user``)."""
        return self._user_form()

    async def async_step_use_token(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """The menu's first choice: the token that is in use (when more than one is, which of them is asked first). What was offered
        is remembered, so that a token removed meanwhile cannot make the choice mean another one."""
        self._tokens = tokens_in_use(self.hass)
        if not self._tokens:  # the token was removed while the menu was open
            return self._user_form()
        if len(self._tokens) > 1 and user_input is None:
            self._offered = [key for key, _lines in self._tokens]
            choices = [SelectOptionDict(value=n, label=label) for n, label in token_choices(self._tokens).items()]
            schema = _form(
                {vol.Required(CONF_TOKEN, default=choices[0]["value"]): SelectSelector(SelectSelectorConfig(options=choices, mode=SelectSelectorMode.LIST))}
            )
            return self.async_show_form(step_id="use_token", data_schema=schema)
        offered = self._offered or [key for key, _lines in self._tokens]
        number = int(user_input[CONF_TOKEN]) if user_input else 0
        if number >= len(offered) or offered[number] not in dict(self._tokens):  # that token is gone: ask again what is left
            return self._token_menu()
        self._key = offered[number]
        return self._stop_form()

    def _asks_for_vehicles(self) -> bool:
        """Whether the line screen offers the map's vehicle pins: only with a token (the positions are its service)."""
        return key_kind(self._key) == "token"

    def _stop_form(self, errors: dict[str, str] | None = None) -> ConfigFlowResult:
        """The second step: part of the stop's name (or its ID)."""
        schema = _form({vol.Required(CONF_QUERY, default=self._query): str, vol.Optional(CONF_MANUAL, default=False): bool})
        return self.async_show_form(step_id="stop", data_schema=schema, errors=errors or {})

    async def async_step_stop(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """The catalogue of stops is searched for what was typed; the stops found are offered next (one found is not asked about)."""
        if user_input is None:
            return self._stop_form()
        if user_input.get(CONF_MANUAL):  # also with a token picked from those in use: its numbers can be typed too
            return await self.async_step_manual()
        self._query = user_input[CONF_QUERY].strip()
        readable, poles = await search_poles(self.hass, self._key, self._query)
        if readable is not True:  # the list of stops could not be read: the numbers can still be typed
            return self._manual_form({"base": "cannot_load_stops"})
        if not poles:
            return self._stop_form({"base": "no_stop_found"})
        if len(poles) > SEARCH_LIMIT:
            return self._stop_form({"base": "too_many_matches"})
        self._found = poles
        stops = stops_of(poles)
        if len(stops) == 1:
            return await self._poles_of(poles)
        return self._pick_form()

    def _pick_form(self) -> ConfigFlowResult:
        """The step that asks which of the stops found, when the name fits more than one."""
        return self.async_show_form(
            step_id="pick",
            data_schema=_form({vol.Required(CONF_STOP): _select(stop_options(stops_of(self._found)))}),
            description_placeholders={"query": self._query},
        )

    async def async_step_pick(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Which stop of those found; then its poles."""
        if user_input is None:
            return self._pick_form()
        return await self._poles_of(stops_of(self._found)[user_input[CONF_STOP]])

    async def _poles_of(self, poles: list[dict[str, Any]]) -> ConfigFlowResult:
        """The poles of the stop picked that have lines today, each with where it goes: one is taken at once, several ask which way
        the passenger goes."""
        try:
            by_pole = await lines_by_pole(self.hass, self._key, poles)
            if all(lines is None for lines in by_pole.values()):
                return self._back({"base": "cannot_load_lines"})
            self._stop_poles = await pole_directions(self.hass, self._key, poles, by_pole)
        except ZTMAuthError:
            return self._user_form({"base": "invalid_api_key"})
        self._lines_of = {nr: lines or [] for nr, lines in by_pole.items()}
        if not self._stop_poles:
            return self._back({"base": "no_lines"})
        if len(self._stop_poles) == 1:
            return await self._line_of(self._stop_poles[0])
        return self._pole_form()

    def _back(self, errors: dict[str, str]) -> ConfigFlowResult:
        """Back to the step before the poles: the choice of the stop when there was one, else the search."""
        return self._pick_form_with(errors) if len(stops_of(self._found)) > 1 else self._stop_form(errors)

    def _pick_form_with(self, errors: dict[str, str]) -> ConfigFlowResult:
        """The choice of the stop, with an error shown."""
        return self.async_show_form(
            step_id="pick",
            data_schema=_form({vol.Required(CONF_STOP): _select(stop_options(stops_of(self._found)))}),
            errors=errors,
            description_placeholders={"query": self._query},
        )

    def _pole_form(self) -> ConfigFlowResult:
        """The third step, when the stop has more than one pole with lines: which way the passenger goes."""
        return self.async_show_form(
            step_id="pole",
            data_schema=_form({vol.Required(CONF_POLE): _select(pole_options(self._stop_poles))}),
            description_placeholders={"stop": self._stop_poles[0]["name"]},
        )

    async def async_step_pole(self, user_input: dict[str, str] | None = None) -> ConfigFlowResult:
        """Which pole: the stop's name and where it goes."""
        if user_input is None:
            return self._pole_form()
        stop_nr = user_input[CONF_POLE].split("/")[1]
        return await self._line_of(next(p for p in self._stop_poles if p["stop_nr"] == stop_nr))

    async def _line_of(self, pole: dict[str, Any]) -> ConfigFlowResult:
        """The pole is picked: which of the lines that stop there is asked next."""
        self._pole = pole
        self._pole_lines = self._lines_of[pole["stop_nr"]]
        return self._line_form()

    def _line_form(self, errors: dict[str, str] | None = None) -> ConfigFlowResult:
        """The last step: which of the lines that stop at the pole, and (with a token) whether its vehicles are shown on the map."""
        return self.async_show_form(
            step_id="line",
            data_schema=_form(
                {
                    vol.Required(CONF_LINE): _select([SelectOptionDict(value=line, label=line) for line in self._pole_lines]),
                    **({vol.Optional(CONF_SHOW_VEHICLES, default=False): bool} if self._asks_for_vehicles() else {}),
                }
            ),
            errors=errors or {},
            description_placeholders={"stop": f"{self._pole['name']} {self._pole['stop_nr']}"},
        )

    async def async_step_line(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Which line: the same checks as the form of the numbers, then the entry (or the stop added to the line's entry)."""
        if user_input is None:
            return self._line_form()
        self._line = user_input[CONF_LINE]
        self._show_vehicles = bool(user_input.get(CONF_SHOW_VEHICLES, False)) and self._asks_for_vehicles()
        outcome = await self._finish(
            {
                CONF_API_KEY: self._key,
                CONF_BUSSTOP_ID: int(self._pole["stop_id"]),
                CONF_BUSSTOP_NR: self._pole["stop_nr"],
                CONF_LINE: self._line,
            }
        )
        return outcome if not isinstance(outcome, str) else self._line_form({"base": outcome})

    async def _finish(self, user_input: dict[str, Any]) -> ConfigFlowResult | str:
        """Check the stop, pole and line with the City and make the entry (or add the stop to the line's entry): the result, or the
        key of the error to show."""
        new_key = (str(user_input[CONF_BUSSTOP_ID]), user_input[CONF_BUSSTOP_NR], user_input[CONF_LINE])
        if self._is_configured(new_key):
            return self.async_abort(reason="already_configured")  # a second sensor of the same stop, pole and line cannot exist
        existing = self._entry_of_line(user_input[CONF_LINE])
        if existing is not None:  # one more stop of a line that is set up: it is asked with the key that line has
            user_input = {**user_input, CONF_API_KEY: entry_api_key(existing) or user_input[CONF_API_KEY]}
        error = await self._error_for(user_input)
        if error is not None:
            return error
        if self._is_configured(new_key):  # another flow may have finished while the City was being asked
            return self.async_abort(reason="already_configured")
        return self._create_or_add(user_input)

    def _manual_form(self, errors: dict[str, str] | None = None) -> ConfigFlowResult:
        """The form of the numbers: the key, the stop ID, the pole and the line typed."""
        reused = self._key in dict(self._tokens)  # a token picked from those in use is kept out of the form: it is not shown whole anywhere
        schema = _form(
            {
                (vol.Optional(CONF_API_KEY, default="") if reused else vol.Required(CONF_API_KEY, default=self._key)): str,
                vol.Required(CONF_BUSSTOP_ID): vol.Coerce(str),  # a text, so the form starts empty; stored as the number it is
                vol.Required(CONF_BUSSTOP_NR): str,
                vol.Required(CONF_LINE, default=self._line): str,
            }
        )
        return self.async_show_form(step_id="manual", data_schema=schema, errors=errors or {})

    async def async_step_manual(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """The form of the numbers: the stop ID, the pole and the line typed by someone who knows them (or when the list of stops
        cannot be read): checked with the City, then an entry with the stop, or one more stop in the line's entry."""
        if user_input is None:
            return self._manual_form()
        user_input = {k: v.strip() if isinstance(v, str) else v for k, v in user_input.items()}
        self._key = user_input.get(CONF_API_KEY) or self._key  # empty: the token picked on the first screen stays
        user_input[CONF_API_KEY] = self._key
        stop_id = _stop_id_of(user_input[CONF_BUSSTOP_ID])
        if stop_id is None:
            return self._manual_form({"base": "invalid_stop_id"})
        user_input[CONF_BUSSTOP_ID] = stop_id
        outcome = await self._finish(user_input)
        return outcome if not isinstance(outcome, str) else self._manual_form({"base": outcome})

    def _key_entry(self) -> ConfigEntry:
        """The entry whose key is replaced: the one a reauth was started for, or the one *Reconfigure* was chosen on."""
        if self.source == config_entries.SOURCE_REAUTH:
            entry = self.hass.config_entries.async_get_entry(self.context["entry_id"])
            assert entry is not None, "the steps that need the entry check that it is there first"
            return entry
        return self._get_reconfigure_entry()

    def _key_done(self) -> ConfigFlowResult:
        """The key is replaced: a reauth is successful, a reconfiguration ends."""
        return self.async_abort(reason="reauth_successful" if self.source == config_entries.SOURCE_REAUTH else "reconfigure_successful")

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        """Home Assistant starts this when the City rejects the key of an entry (and when an old key is found, as the City's old API is gone):
        it asks for a new key; an old key may also be replaced by a token another line has."""
        if const.TRANSITOUS_ONLY:
            return self.async_abort(reason="reauth_successful")
        entry = self.hass.config_entries.async_get_entry(self.context["entry_id"])
        if entry is not None and key_can_change(entry) and self._offers_reuse(entry):
            return self._key_menu("reauth_menu", ["reauth_confirm", "reauth_reuse"], entry)
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_menu(self, user_input: dict[str, str] | None = None) -> ConfigFlowResult:
        """Home Assistant wants a step for every menu it shows (a choice is routed past it): the same menu again."""
        return self._key_menu("reauth_menu", ["reauth_confirm", "reauth_reuse"], self._key_entry())

    async def async_step_reauth_reuse(self, user_input: dict[str, str] | None = None) -> ConfigFlowResult:
        """Use the token another line has for the entry of the reauth (see ``KeyChoice``)."""
        return await self._reuse_step("reauth_reuse", user_input)  # type: ignore[no-any-return]

    async def async_step_reauth_confirm(self, user_input: dict[str, str] | None = None) -> ConfigFlowResult:
        """Ask for a new API key or token for an entry whose key the City rejects; the rest of the entry stays."""
        entry = self.hass.config_entries.async_get_entry(self.context["entry_id"])
        if entry is None or not key_can_change(entry):
            return self.async_abort(reason="unknown")
        errors = {}
        if user_input is not None:
            key = user_input[CONF_API_KEY].strip()
            error, self.key_works = await key_error(self.hass, entry, key)
            if error is None or self.key_works:  # that the line does not run today is not the key's fault
                save_key(self.hass, entry, key)
                await self._also_for_other_lines(entry, key, user_input)
                return self.async_abort(reason="reauth_successful")
            errors["base"] = error
        return self.async_show_form(
            step_id="reauth_confirm", data_schema=_form({vol.Required(CONF_API_KEY): str, **self._all_lines_field(entry)}), errors=errors
        )

    async def async_step_reconfigure(self, user_input: dict[str, str] | None = None) -> ConfigFlowResult:
        """*Reconfigure* on a line (Home Assistant's own menu item): replace its API key or token, nudging an old key to a token.
        An old key, when another line has a token, first offers to use that token."""
        if const.TRANSITOUS_ONLY:
            return self.async_abort(reason="manage_stops")
        entry = self._get_reconfigure_entry()
        if user_input is None and key_can_change(entry) and self._offers_reuse(entry):
            return self._key_menu("reconfigure_menu", ["reconfigure_form", "reconfigure_reuse"], entry)
        return await self._reconfigure_key(user_input)

    async def async_step_reconfigure_menu(self, user_input: dict[str, str] | None = None) -> ConfigFlowResult:
        """Home Assistant wants a step for every menu it shows (a choice is routed past it): the same menu again."""
        return self._key_menu("reconfigure_menu", ["reconfigure_form", "reconfigure_reuse"], self._key_entry())

    async def async_step_reconfigure_form(self, user_input: dict[str, str] | None = None) -> ConfigFlowResult:
        """The form of the new key, chosen from the menu of *Reconfigure*."""
        return await self._reconfigure_key(None)

    async def async_step_reconfigure_reuse(self, user_input: dict[str, str] | None = None) -> ConfigFlowResult:
        """Use the token another line has for the entry of *Reconfigure* (see ``KeyChoice``)."""
        return await self._reuse_step("reconfigure_reuse", user_input)  # type: ignore[no-any-return]

    async def async_step_reconfigure_token(self, user_input: dict[str, str] | None = None) -> ConfigFlowResult:
        """The same step for an entry that already has a token: its form does not ask for an old key."""
        return await self._reconfigure_key(user_input)

    async def _reconfigure_key(self, user_input: dict[str, str] | None) -> ConfigFlowResult:
        """Ask for the new key (the same check and the same saving as *Configure* and the notice in Repairs), then end the flow;
        the entry reloads once with it and a reauth that was waiting for it is closed."""
        entry = self._get_reconfigure_entry()
        api_key = entry_api_key(entry)
        if api_key is None or not key_can_change(entry):
            return self.async_abort(reason="unknown")
        errors = {}
        if user_input is not None:
            key = user_input[CONF_API_KEY].strip()
            error, works = await key_error(self.hass, entry, key)
            if error is None or works:  # that the line does not run today is not the key's fault
                save_key(self.hass, entry, key)
                await close_reauth(self.hass, entry)
                await self._also_for_other_lines(entry, key, user_input)
                return self.async_abort(reason="reconfigure_successful")
            errors["base"] = error
        return self.async_show_form(
            step_id="reconfigure" if key_kind(api_key) == "legacy" else "reconfigure_token",
            data_schema=_form({vol.Required(CONF_API_KEY): str, **self._all_lines_field(entry)}),
            errors=errors,
            description_placeholders={"current": _host_of(api_key), "portal": KEY_PORTAL_URL},
        )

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


def _stop_id_of(value: object) -> int | None:
    """The stop ID typed in a form as the number the entry stores, or None when it is not one (up to nine digits, spaces around are removed)."""
    text = str(value).strip()
    return int(text) if text.isascii() and text.isdigit() and len(text) <= 9 else None  # a longer one cannot be a stop


def _stop_unique_id(stop_id: str | int, stop_nr: str) -> str:
    """The unique ID of a stop's subentry: ``<stop id>_<pole number>``, which is also what makes a stop impossible to add twice."""
    return f"{stop_id}_{stop_nr}"


def key_can_change(entry: ConfigEntry) -> bool:
    """An entry whose data cannot be read is not changed blindly: a 1.1.x entry needs its stop, a line needs only its key."""
    return not const.TRANSITOUS_ONLY and entry_api_key(entry) is not None and (is_line_entry(entry) or bool(stop_units(entry)))


async def key_error(hass: HomeAssistant, entry: ConfigEntry, key: str) -> tuple[str | None, bool]:
    """``(error key, key works)`` for a new key of this entry (see ``error_for``): the City is asked with the entry's stop,
    or with the first stop of a line. A line that has no stop left has only the shape of the key to check."""
    units = stop_units(entry)
    if not units:
        return (None, True) if key_kind(key) is not None else ("invalid_api_key", False)
    unit = units[0]
    return await error_for(
        hass,
        {CONF_API_KEY: key, CONF_BUSSTOP_ID: unit.stop_id, CONF_BUSSTOP_NR: unit.stop_nr, CONF_LINE: unit.line},
        check_stop_number=False,  # an old entry keeps the number it has; only the key is asked for here
    )


def _host_of(api_key: str) -> str:
    """The City host the key belongs to, for the Configure form (neutral in every language); '?' for a key of neither kind."""
    kind = key_kind(api_key)
    if kind == "legacy":
        return "api.um.warszawa.pl"
    return "dane.um.warszawa.pl" if kind is not None else "?"


# The spellings of the key that the setup reads (see _entry_values); an option with one of them overrides the data.
_KEY_SPELLINGS = ("api_key", "apikey", "apiKey")


def _with_key(entry: ConfigEntry, key: str) -> dict[str, Any]:
    """The ``data`` and ``options`` of the entry with ``key`` as its key: the canonical field of the data is set and an
    option that overrides it (a restored entry may have one: options win over data) is dropped, so the new key is used."""
    return {
        "data": {**entry.data, CONF_API_KEY: key},
        "options": {k: v for k, v in entry.options.items() if k not in _KEY_SPELLINGS},
    }


def save_key(hass: HomeAssistant, entry: ConfigEntry, key: str) -> None:
    """Save a new key in the entry and make sure the entry runs with it.

    A loaded entry reloads itself through its update listener when its data changed; any other state has no listener (the
    setup failed or is being retried), and the same key again is no change: it is reloaded here."""
    loaded = entry.state is config_entries.ConfigEntryState.LOADED  # read first: the update may start a reload
    changed = hass.config_entries.async_update_entry(entry, **_with_key(entry, key))
    if not (loaded and changed):
        hass.config_entries.async_schedule_reload(entry.entry_id)


async def close_reauth(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """A re-authentication that was waiting for this key is done. Home Assistant 2026.10 closes it when the entry reloads;
    older versions leave the flow open, and aborting a flow through the manager does not remove the Repairs issue and the
    notification that went with it, so they are cleared here (what Home Assistant itself does when it removes an entry)."""
    flows = hass.config_entries.flow
    for flow in flows.async_progress_by_handler(DOMAIN, match_context={"entry_id": entry.entry_id, "source": "reauth"}):
        flows.async_abort(flow["flow_id"])
    ir.async_delete_issue(hass, HOMEASSISTANT_DOMAIN, f"config_entry_reauth_{entry.domain}_{entry.entry_id}")
    if not flows.async_progress_by_handler(DOMAIN, match_context={"source": "reauth"}) and hass.services.has_service(
        "persistent_notification", "dismiss"
    ):
        await hass.services.async_call(
            "persistent_notification", "dismiss", {"notification_id": "config_entry_reconfigure"}, blocking=True
        )


class ZtmWarsawOptionsFlow(KeyChoice, config_entries.OptionsFlow):
    """*Configure*: replace the API key or token of the entry, e.g. an old key by a token of the new API."""

    def __init__(self, config_entry: ConfigEntry) -> None:
        """Keep the entry whose key is changed."""
        self._config_entry = config_entry

    def _key_entry(self) -> ConfigEntry:
        """The entry *Configure* was chosen on."""
        return self._config_entry

    def _key_done(self) -> ConfigFlowResult:
        """The key is replaced: the dialog ends and the options stay as they are."""
        return self.async_create_entry(title="", data=dict(self._config_entry.options))

    async def async_step_init(self, user_input: dict[str, str] | None = None) -> ConfigFlowResult:
        """The step of *Configure* for an entry with an old (UUID) key: the form for the new key, nudging to a token (a menu first when
        another line has a token that could be used). An entry that has a token gets ``async_step_token``; both go through ``_change_key``."""
        if const.TRANSITOUS_ONLY:
            return await self.async_step_gps(user_input)
        entry = self._config_entry
        if user_input is None and key_can_change(entry) and self._offers_reuse(entry):
            return self._key_menu("menu", ["paste", "reuse"], entry)
        return await self._change_key(user_input)

    async def async_step_gps(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Opt into either GPS consumer for this line without touching unrelated options."""
        options = dict(self._config_entry.options)
        keys = (const.CONF_GPS_MAP, const.CONF_GPS_DISTANCE)
        if user_input is not None:
            options.update({key: user_input[key] for key in keys})
            return self.async_create_entry(title="", data=options)
        fields = {vol.Required(key, default=bool(options.get(key))): BooleanSelector() for key in keys}
        return self.async_show_form(step_id="gps", data_schema=_form(fields))

    async def async_step_menu(self, user_input: dict[str, str] | None = None) -> ConfigFlowResult:
        """Home Assistant wants a step for every menu it shows (a choice is routed past it): the same menu again."""
        return self._key_menu("menu", ["paste", "reuse"], self._config_entry)

    async def async_step_paste(self, user_input: dict[str, str] | None = None) -> ConfigFlowResult:
        """The form of the new key, chosen from the menu of *Configure*."""
        return await self._change_key(None)

    async def async_step_reuse(self, user_input: dict[str, str] | None = None) -> ConfigFlowResult:
        """Use the token another line has (see ``KeyChoice``)."""
        return await self._reuse_step("reuse", user_input)  # type: ignore[no-any-return]

    async def async_step_token(self, user_input: dict[str, str] | None = None) -> ConfigFlowResult:
        """The same step for an entry that already has a token: its form does not ask for an old key."""
        return await self._change_key(user_input)

    def _options_with(self, user_input: dict[str, Any], has_token: bool) -> dict[str, Any]:
        """The options of the entry as they are now, with the choice of the vehicles on the map when the line has a token."""
        options = dict(self._config_entry.options)
        if has_token:
            options[CONF_SHOW_VEHICLES] = bool(user_input.get(CONF_SHOW_VEHICLES, False))
        return options

    async def _change_key(self, user_input: dict[str, str] | None) -> ConfigFlowResult:
        """Ask for the new key (the nudge to a token for an old key, a plain form for a token), check it with the City and save it.

        The entry reloads once with the new key; a reauth that was waiting for it is closed.
        """
        entry = self._config_entry
        api_key = entry_api_key(entry)
        if api_key is None or not key_can_change(entry):
            return self.async_abort(reason="unknown")
        has_token = key_kind(api_key) == "token"
        errors = {}
        if user_input is not None:
            key = (user_input.get(CONF_API_KEY) or "").strip()
            # A line with a token also chooses here whether its vehicles are on the map; leaving the token empty keeps the one it has.
            if has_token and not key:
                return self.async_create_entry(title="", data=self._options_with(user_input, has_token))
            error, works = await key_error(self.hass, entry, key)
            if error is None or works:  # that the line does not run today is not the key's fault
                save_key(self.hass, entry, key)
                await close_reauth(self.hass, entry)
                await self._also_for_other_lines(entry, key, user_input)
                return self.async_create_entry(title="", data=self._options_with(user_input, has_token))  # read after the key was saved: it may drop an option
            errors["base"] = error
        schema: dict[Any, Any] = {vol.Required(CONF_API_KEY): str, **self._all_lines_field(entry)}
        if has_token:
            schema = {
                vol.Optional(CONF_API_KEY, default=""): str,
                vol.Required(CONF_SHOW_VEHICLES, default=bool(entry.options.get(CONF_SHOW_VEHICLES, False))): bool,
            }
        return self.async_show_form(
            step_id="init" if key_kind(api_key) == "legacy" else "token",  # an old key is nudged to the token, a token is not
            data_schema=_form(schema),
            errors=errors,
            description_placeholders={"current": _host_of(api_key), "portal": KEY_PORTAL_URL},
        )


class ZtmStopSubentryFlow(TransitousSteps, ConfigSubentryFlow):
    """*Add stop*: another stop (and pole) of the line, asked with the key the line already has."""

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        """*Reconfigure* on a stop: how many minutes it takes to walk to it. The sensor of the stop then skips the departures
        that are sooner than that (they cannot be caught); 0 is no walking time, the default."""
        entry = self._get_entry()
        subentry = self._get_reconfigure_subentry()
        if const.TRANSITOUS_ONLY and user_input and user_input.get("remap"):
            return self._begin_search(line_of(entry), subentry, int(user_input[CONF_WALKING_TIME]))  # type: ignore[no-any-return]
        if user_input is not None:
            data = {**subentry.data, CONF_WALKING_TIME: int(user_input[CONF_WALKING_TIME])}
            return self.async_update_and_abort(entry, subentry, data=data)
        schema = _form(
            {
                **({vol.Optional("remap", default=False): bool} if const.TRANSITOUS_ONLY else {}),
                vol.Required(CONF_WALKING_TIME, default=walking_minutes_of(subentry.data)): NumberSelector(
                    NumberSelectorConfig(
                        min=0, max=MAX_WALKING_TIME, step=1, unit_of_measurement="min", mode=NumberSelectorMode.BOX
                    )
                )
            }
        )
        return self.async_show_form(step_id="reconfigure", data_schema=schema, description_placeholders={"stop": subentry.title})

    def __init__(self) -> None:
        """What the steps hand on to each other: what was searched, the poles found and the poles of the stop picked that the line serves."""
        self._query = ""
        self._found: list[dict[str, Any]] = []
        self._line_poles: list[dict[str, Any]] = []

    def _line_and_key(self) -> tuple[str, str] | None:
        """The line of the entry and its key (the line is fixed: only the stop is asked), or None when the entry cannot be read."""
        entry = self._get_entry()
        api_key, line = entry_api_key(entry), line_of(entry)
        return (line, api_key) if api_key is not None and line is not None else None

    def _user_form(self, line: str, errors: dict[str, str] | None = None) -> SubentryFlowResult:
        """The first step: part of the stop's name (or its ID), or "I know the numbers"."""
        schema = _form({vol.Optional(CONF_QUERY, default=self._query): str, vol.Optional(CONF_MANUAL, default=False): bool})
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors or {}, description_placeholders={"line": line})

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        """*Add stop*: part of the stop's name; the catalogue is searched, and the stops found are offered next (one is not asked about).
        A catalogue that cannot be read, or "I know the numbers", leads to the form of the numbers."""
        if const.TRANSITOUS_ONLY:
            return self._begin_search(line_of(self._get_entry()))  # type: ignore[no-any-return]
        known = self._line_and_key()
        if known is None:
            return self.async_abort(reason="unknown")
        line, api_key = known
        if user_input is None:
            return self._user_form(line)
        if user_input.get(CONF_MANUAL):
            return await self.async_step_manual()
        self._query = str(user_input.get(CONF_QUERY, "")).strip()
        if not self._query:
            return self._user_form(line, {"base": "choose_a_stop"})
        readable, poles = await search_poles(self.hass, api_key, self._query)
        if readable is not True:
            return self._manual_form(line, {"base": "cannot_load_stops"})
        if not poles:
            return self._user_form(line, {"base": "no_stop_found"})
        if len(poles) > SEARCH_LIMIT:
            return self._user_form(line, {"base": "too_many_matches"})
        self._found = poles
        if len(stops_of(poles)) == 1:
            return await self._poles_of(line, api_key, poles)
        return self._pick_form(line)

    def _pick_form(self, line: str) -> SubentryFlowResult:
        """Which of the stops found, when the name fits more than one."""
        return self.async_show_form(
            step_id="pick",
            data_schema=_form({vol.Required(CONF_STOP): _select(stop_options(stops_of(self._found)))}),
            description_placeholders={"line": line, "query": self._query},
        )

    async def async_step_pick(self, user_input: dict[str, str] | None = None) -> SubentryFlowResult:
        """Which stop of those found; then the poles of it the line serves."""
        known = self._line_and_key()
        if known is None or user_input is None:
            return self.async_abort(reason="unknown")
        line, api_key = known
        return await self._poles_of(line, api_key, stops_of(self._found)[user_input[CONF_STOP]])

    async def _poles_of(self, line: str, api_key: str, poles: list[dict[str, Any]]) -> SubentryFlowResult:
        """The poles of the stop the line serves, each with where the line goes from there: one is added at once, several ask which."""
        try:
            found = await poles_for_line(self.hass, api_key, poles, line)
        except ZTMAuthError:
            return self._user_form(line, {"base": "invalid_api_key"})
        if found is None:
            return self._user_form(line, {"base": "api_connection_error"})
        self._line_poles = found
        if not self._line_poles:
            return self._user_form(line, {"base": "line_not_found"})
        if len(self._line_poles) > 1:
            return self._pole_form(line)
        return await self._add(line, api_key, self._line_poles[0])

    async def async_step_pole(self, user_input: dict[str, str] | None = None) -> SubentryFlowResult:
        """Which pole of the stop (the line serves more than one): the stop is added with it."""
        known = self._line_and_key()
        if known is None or user_input is None:
            return self.async_abort(reason="unknown")
        line, api_key = known
        stop_nr = user_input[CONF_POLE].split("/")[1]
        pole = next(p for p in self._line_poles if p["stop_nr"] == stop_nr)  # the form only lets a pole of the list through
        return await self._add(line, api_key, pole)

    async def _add(self, line: str, api_key: str, pole: dict[str, Any]) -> SubentryFlowResult:
        """Check the pole with the line's key and add it, or show what went wrong."""
        outcome = await self._finish(line, api_key, int(pole["stop_id"]), pole["stop_nr"])
        if not isinstance(outcome, str):
            return outcome
        return self._user_form(line, {"base": outcome}) if len(self._line_poles) == 1 else self._pole_form(line, {"base": outcome})

    def _pole_form(self, line: str, errors: dict[str, str] | None = None) -> SubentryFlowResult:
        """The last step: which of the poles the line serves."""
        return self.async_show_form(
            step_id="pole",
            data_schema=_form({vol.Required(CONF_POLE): _select(pole_options(self._line_poles))}),
            errors=errors or {},
            description_placeholders={"line": line, "stop": self._line_poles[0]["name"]},
        )

    async def _finish(self, line: str, api_key: str, stop_id: int, stop_nr: str) -> SubentryFlowResult | str:
        """Check the pole with the line's key (the line must stop there) and add it as a subentry: the result, or the key of the error to show."""
        if any((str(stop_id), stop_nr, line) in stop_keys(e) for e in self.hass.config_entries.async_entries(DOMAIN)):
            return self.async_abort(reason="already_configured")
        error, _ = await error_for(self.hass, {CONF_API_KEY: api_key, CONF_BUSSTOP_ID: stop_id, CONF_BUSSTOP_NR: stop_nr, CONF_LINE: line})
        if error is not None:
            return error
        if any((str(stop_id), stop_nr, line) in stop_keys(e) for e in self.hass.config_entries.async_entries(DOMAIN)):
            return self.async_abort(reason="already_configured")  # added by another flow while the City was asked
        return self.async_create_entry(
            title=f"{stop_id}/{stop_nr}",
            data={CONF_BUSSTOP_ID: stop_id, CONF_BUSSTOP_NR: stop_nr},
            unique_id=_stop_unique_id(stop_id, stop_nr),
        )

    def _manual_form(self, line: str, errors: dict[str, str] | None = None) -> SubentryFlowResult:
        """The form of the numbers: the stop ID and the pole typed."""
        schema = _form({vol.Required(CONF_BUSSTOP_ID): vol.Coerce(str), vol.Required(CONF_BUSSTOP_NR): str})
        return self.async_show_form(step_id="manual", data_schema=schema, errors=errors or {}, description_placeholders={"line": line})

    async def async_step_manual(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        """The form of the numbers: the stop ID and the pole, checked with the line's key."""
        known = self._line_and_key()
        if known is None:
            return self.async_abort(reason="unknown")
        line, api_key = known
        if user_input is None:
            return self._manual_form(line)
        stop_id, stop_nr = _stop_id_of(user_input[CONF_BUSSTOP_ID]), user_input[CONF_BUSSTOP_NR].strip()
        if stop_id is None:
            return self._manual_form(line, {"base": "invalid_stop_id"})
        outcome = await self._finish(line, api_key, stop_id, stop_nr)
        return outcome if not isinstance(outcome, str) else self._manual_form(line, {"base": outcome})
