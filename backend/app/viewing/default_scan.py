"""内見で最初に見せるスキャン。"""

from app.properties.models import Property, PropertyScan


def default_scan_of(chosen: Property) -> PropertyScan:
    return next(scan for scan in chosen.scans if scan.is_default)
