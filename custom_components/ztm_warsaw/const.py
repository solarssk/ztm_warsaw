"""The names and constants shared by the whole integration: the domain, the keys of the entry's data, the platforms."""

from homeassistant.const import Platform

DOMAIN = "ztm_warsaw"
REPOSITORY_URL = "https://github.com/solarssk/ztm_warsaw"

CONF_API_KEY = "api_key"
CONF_BUSSTOP_ID = "busstop_id"
CONF_BUSSTOP_NR = "busstop_nr"
CONF_LINE = "line"
CONF_DEPARTURES = "departures"  # still stored in the entry (the shape is frozen), no longer asked
CONF_GPS_MAP = "gps_map"
CONF_GPS_DISTANCE = "gps_distance"
GPS_ATTRIBUTION = "Miasto Stołeczne Warszawa (https://api.um.warszawa.pl/) · mkuran.pl"
CONF_SHOW_VEHICLES = "show_vehicles"  # 1.2.1 migration only
CONF_WALKING_TIME = "walking_time"  # minutes from the user to the stop, kept in the data of the stop (0: no walking time)
MAX_WALKING_TIME = 120
NEXT_DEPARTURES = 3  # the departures after the next one that the sensor lists (Next 1 ... Next 3)

PLATFORMS = [Platform.SENSOR, Platform.CALENDAR, Platform.GEO_LOCATION]
TRANSITOUS_ATTRIBUTION = "Transitous (https://transitous.org/sources/) · © OpenStreetMap contributors"
