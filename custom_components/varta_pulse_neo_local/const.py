from datetime import timedelta

DOMAIN = "varta_pulse_neo_local"
MANUFACTURER = "VARTA"
MODEL = "pulse neo"

CONF_UNIT_ID = "unit_id"

DEFAULT_PORT = 502
DEFAULT_UNIT_ID = 1
MODBUS_SCAN_INTERVAL = timedelta(seconds=10)
WEB_SCAN_INTERVAL = timedelta(seconds=60)
