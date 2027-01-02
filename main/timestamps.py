import re
from datetime import timedelta
import dateutil.parser

# Hours ahead of UTC. IST is read as India and CST/CDT as US Central.
ZONES = {
    "UTC": 0, "GMT": 0, "WET": 0, "WEST": 1, "BST": 1, "CET": 1, "CEST": 2, "EET": 2, "EEST": 3,
    "MSK": 3, "IST": 5.5, "ICT": 7, "HKT": 8, "SGT": 8, "ULAT": 8, "ULAST": 9, "JST": 9, "KST": 9,
    "AEST": 10, "AEDT": 11, "NZST": 12, "NZDT": 13, "EST": -5, "EDT": -4, "CST": -6, "CDT": -5,
    "MST": -7, "MDT": -6, "PST": -8, "PDT": -7, "AKST": -9, "AKDT": -8, "HST": -10,
}
OFFSET = re.compile(r"\s+(?:GMT|UTC)?([+-])(\d{1,2})(?::?(\d{2}))?$")
NAME = re.compile(r"\s+(?!AM$|PM$)([A-Z]{2,5})$")


def parse_timestamp(text):
    """
    Returns (local, utc) strings. Local is the wall clock printed in the export and drives
    the charts. UTC identifies the event, so re-exports from another zone don't duplicate it.
    An unknown zone falls back to utc = local.
    """
    text = " ".join(text.split())
    offset = timedelta()

    if match := OFFSET.search(text):
        sign = 1 if match[1] == "+" else -1
        offset = sign * timedelta(hours=int(match[2]), minutes=int(match[3] or 0))
        text = text[:match.start()]
    elif match := NAME.search(text):
        offset = timedelta(hours=ZONES.get(match[1], 0))
        text = text[:match.start()]

    local = dateutil.parser.parse(text).replace(tzinfo=None)
    form = "%Y-%m-%d %H:%M:%S"
    return local.strftime(form), (local - offset).strftime(form)
