"""Build deterministic synthetic fixtures for the dependency engine.

All data is dummy: domain ``example.internal``, IPs in ``10.0.0.0/24``.
Column headers are read from ``source_file_schemas.md`` so they match the
real export schemas exactly.

Run from backend/:
    ../.venv/bin/python tests/dependency/fixtures/build_fixtures.py
"""

from __future__ import annotations

import csv
import io
import re
import uuid
import zipfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from openpyxl import Workbook

HERE = Path(__file__).resolve().parent
SCHEMA_MD = HERE.parents[3] / "source_file_schemas.md"
NS = uuid.UUID("6f1c2a3e-0000-4000-8000-000000000001")
DOMAIN = "example.internal"
FIXED_TS = datetime(2026, 1, 1, 0, 0, 0)

# ---------------------------------------------------------------- schema headers

_SECTION_RE = re.compile(r"^## (\d+)\. ")
_BULLET_RE = re.compile(r"^\* `(.+)`\s*$")


def load_schema_headers() -> dict[int, list[str]]:
    sections: dict[int, list[str]] = {}
    current: int | None = None
    for line in SCHEMA_MD.read_text(encoding="utf-8").splitlines():
        m = _SECTION_RE.match(line)
        if m:
            current = int(m.group(1))
            sections[current] = []
            continue
        m = _BULLET_RE.match(line)
        if m and current is not None:
            sections[current].append(m.group(1))
    assert sorted(sections) == [1, 2, 3, 4, 5, 6], sections.keys()
    return sections


H = load_schema_headers()
ARM_H = H[1]
AXONIUS_H = list(H[2])
# Source doc deduplicates this header; the real export has it twice.
_i = AXONIUS_H.index("Aggregated: Preferred CPUs: Cores")
AXONIUS_H.insert(_i + 1, "Aggregated: Preferred CPUs: Cores")
BAAS_H = H[3]
CMDB_H = H[4]
VISUAL_H = H[5]
RVTOOLS_H = H[6]

# ---------------------------------------------------------------- domain data


@dataclass(frozen=True)
class Server:
    name: str
    ip: str
    status: str  # operational | retired | numeric7
    os_family: str  # Windows | Linux
    cpus: int
    ram_gb: int
    disk_gb: int
    smbios: str = ""
    rv_ip: str = ""  # RVTools IP when it differs from CMDB (IP conflict case)

    @property
    def fqdn(self) -> str:
        return f"{self.name}.{DOMAIN}"

    @property
    def smbios_uuid(self) -> str:
        return self.smbios or str(uuid.uuid5(NS, "smbios:" + self.name))

    @property
    def vmware_serial(self) -> str:
        pairs = [self.smbios_uuid.replace("-", "")[i : i + 2] for i in range(0, 32, 2)]
        return "VMware-" + " ".join(pairs[:8]) + "-" + " ".join(pairs[8:])

    @property
    def vm_uuid(self) -> str:
        return str(uuid.uuid5(NS, "vm:" + self.name))

    @property
    def os_string(self) -> str:
        if self.os_family == "Windows":
            return "Microsoft Windows Server 2019 Standard"
        return "Red Hat Enterprise Linux 8.9"


SERVERS = {
    s.name: s
    for s in [
        Server("appsrv01", "10.0.0.11", "operational", "Windows", 4, 16, 120,
               smbios="421a2b3c-4d5e-6f70-8192-a3b4c5d6e7f8"),
        Server("appsrv02", "10.0.0.12", "operational", "Windows", 4, 16, 120),
        Server("dbsrv01", "10.0.0.13", "operational", "Linux", 8, 32, 500),
        Server("dbsrv02", "10.0.0.14", "operational", "Linux", 8, 32, 500),
        Server("appsrv03", "10.0.0.15", "retired", "Windows", 2, 8, 80),
        Server("dbsrv03", "10.0.0.16", "numeric7", "Linux", 8, 32, 500),
        Server("appsrv01-old", "10.0.0.19", "retired", "Windows", 4, 16, 120),
        Server("shrsrv01", "10.0.0.31", "operational", "Linux", 2, 8, 100),
        Server("shrsrv02", "10.0.0.32", "operational", "Linux", 2, 8, 100),
        Server("shrsrv03", "10.0.0.33", "operational", "Linux", 2, 8, 100),
        Server("ipconf01", "10.0.0.40", "operational", "Linux", 2, 8, 80, rv_ip="10.0.0.41"),
        Server("rvonly01", "10.0.0.50", "operational", "Linux", 2, 4, 60),
    ]
}

# (number, name, short name)
APPS = [
    ("APM0000001", "Sample Monitoring App", "SMA"),
    ("APM0000002", "Alpha Advisor Site", "AAS"),
    ("APM0000003", "Alpha Balancing Engine", "ABE"),
    ("APM0000004", "Beta Event Publisher", "BEP"),
    ("APM0000005", "Beta Audit Service", "BAS"),
    ("APM0000006", "Gamma Member Service", "GMS"),
    ("APM0000007", "Gamma Security Service", "GSS"),
]
# service number -> (name, owning app index); each app owns exactly one service
SERVICES = [(f"BSN000000{i + 1}", f"{APPS[i][1]} - AS", APPS[i][0]) for i in range(7)]

# service number -> servers it runs on (ground truth for the fixture)
SERVICE_SERVERS = {
    "BSN0000001": ["appsrv01", "appsrv02", "dbsrv01", "dbsrv02", "appsrv01-old", "appsrv03"],
    "BSN0000002": ["shrsrv01", "ipconf01"],
    "BSN0000003": ["shrsrv01"],
    "BSN0000004": ["shrsrv02"],
    "BSN0000005": ["shrsrv02"],
    "BSN0000006": ["shrsrv03"],
    "BSN0000007": ["shrsrv03"],
}

# Which servers each source contains (order is row order)
CMDB_SERVERS = ["appsrv01", "appsrv02", "dbsrv01", "dbsrv02", "appsrv03", "dbsrv03",
                "appsrv01-old", "shrsrv01", "shrsrv02", "shrsrv03", "ipconf01"]
AXONIUS_SERVERS = ["appsrv01", "appsrv02", "dbsrv01", "dbsrv02", "appsrv01-old",
                   "shrsrv01", "shrsrv02", "shrsrv03"]
RVTOOLS_EXPORT_A = ["appsrv01", "appsrv02", "dbsrv01", "shrsrv01", "shrsrv02",
                    "ipconf01", "appsrv01-old"]
RVTOOLS_EXPORT_B = ["appsrv02", "dbsrv02", "shrsrv03", "rvonly01"]  # appsrv02 duplicated
VCENTER_NAME = f"vcenter-a.{DOMAIN}"
VCENTER_UUID = str(uuid.uuid5(NS, "vcenter:a"))
ESX_HOST = f"esx01.{DOMAIN}"

# ---------------------------------------------------------------- record helpers


def _check(values: dict, headers: list[str], source: str) -> None:
    unknown = set(values) - set(headers)
    if unknown:
        raise KeyError(f"{source}: unknown columns {sorted(unknown)}")


def _csv_cell(v: object) -> str:
    return "" if v is None else str(v)


def write_csv(name: str, headers: list[str], records: list[dict]) -> None:
    path = HERE / name
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(headers)
        for rec in records:
            _check(rec, headers, name)
            w.writerow([_csv_cell(rec.get(h, "")) for h in headers])


def write_xlsx(name: str, sheet: str, headers: list[str], records: list[dict]) -> None:
    wb = Workbook()
    wb.properties.created = FIXED_TS
    wb.properties.modified = FIXED_TS
    wb.properties.creator = "synthetic-fixture-builder"
    ws = wb.active
    ws.title = sheet
    ws.append(headers)
    for rec in records:
        _check(rec, headers, name)
        ws.append([rec.get(h, "") for h in headers])
    buf = io.BytesIO()
    wb.save(buf)
    _pin_zip_timestamps(buf.getvalue(), HERE / name)


def _pin_zip_timestamps(data: bytes, path: Path) -> None:
    """Rewrite the xlsx zip with fixed entry times so output bytes are reproducible."""
    stamp = (FIXED_TS.year, FIXED_TS.month, FIXED_TS.day, 0, 0, 0)
    fixed = FIXED_TS.strftime("%Y-%m-%dT%H:%M:%SZ")
    with zipfile.ZipFile(io.BytesIO(data)) as src, zipfile.ZipFile(path, "w") as dst:
        for info in src.infolist():
            payload = src.read(info.filename)
            if info.filename == "docProps/core.xml":  # openpyxl stamps save time here
                payload = re.sub(rb"(<dcterms:(?:created|modified)[^>]*>)[^<]*(</dcterms)",
                                 rb"\g<1>" + fixed.encode() + rb"\g<2>", payload)
            dst.writestr(zipfile.ZipInfo(info.filename, date_time=stamp), payload,
                         compress_type=zipfile.ZIP_DEFLATED)


# ---------------------------------------------------------------- per-source rows


def arm_rows() -> list[dict]:
    rows = []
    for number, name, short in APPS:
        rows.append({
            "Number": number,
            "Name": name,
            "Application family": "Dummy Family",
            "Description": f"Synthetic application {name}",
            "Short name": short,
            "Install Status": "Installed",
            "Company": "Example Corp",
            "Portfolio": "Dummy Portfolio",
            "Business criticality": "Medium",
            "Data classification": "Internal",
            "Application type": "Custom",
            "Architecture type": "Monolith",
            "Install type": "Production",
            "Internet accessible": "No",
            "Platform host Support group": "Dummy Support Group",
            "Business owner": "dummy.business.owner",
            "IT Application owner": "dummy.app.owner",
            "Application Assessor": "dummy.assessor",
            "Application Architect": "dummy.architect",
            "Resiliency Status": "Not assessed",
            "Updated": "2026-11-30 08:00:00",
            "Created": "2019-03-14 10:22:01",
            "Created by": "dummy.admin",
            "Environment": "Production",
            "DNS Domain": DOMAIN,
            "Platform": "Virtual",
        })
    return rows


def axonius_rows() -> list[dict]:
    rows = []
    for name in AXONIUS_SERVERS:
        s = SERVERS[name]
        retired = s.status == "retired"
        cpu_cores = str(s.cpus)
        rows.append({
            "Aggregated: Adapter Connections": "vsphere-dummy:1; servicenow-dummy:1",
            "Aggregated: Preferred Asset Name": name,
            "Aggregated: Preferred Company": "Example Corp",
            "Aggregated: Preferred Config Item ID": f"CID-{name}",
            "Aggregated: Preferred CPUs: Cores": cpu_cores,
            "Aggregated: Preferred CPUs: Logical Cores": cpu_cores,
            "Aggregated: Preferred CPUs: Architecture": "x86_64",
            "Aggregated: Preferred Device Type": "Server",
            "Aggregated: Preferred Domain": DOMAIN,
            "Aggregated: Preferred Host Name": name,
            "Aggregated: Preferred Host Name (FQDN)": s.fqdn,
            "Aggregated: Preferred Is Virtual": "True",
            "Aggregated: Preferred Latest Last Seen": "2026-11-30 07:45:00",
            "Aggregated: Preferred Location Name": "DC-EXAMPLE-1",
            "Aggregated: Preferred OS: Full String": s.os_string,
            "Aggregated: Preferred OS: Type": s.os_family,
            "Aggregated: Preferred Serial Number (VMware formatted)": s.vmware_serial,
            "Aggregated: Preferred Status": "Retired" if retired else "Online",
            "Aggregated: Preferred Total CPU Cores": cpu_cores,
            "Aggregated: Preferred Total RAM (GB)": str(s.ram_gb),
            "Aggregated: Preferred Total Disk Space (GB)": str(s.disk_gb),
            "Aggregated: Preferred Total Physical Processors": "1",
        })
    return rows


def _cmdb_labels(s: Server) -> dict:
    if s.status == "retired":
        return {"install_status": "Retired", "operational_status": "Non-Operational",
                "hardware_status": "Retired"}
    if s.status == "numeric7":
        # ServiceNow numeric code 7 (retired); status fields deliberately sparse
        return {"install_status": "7", "operational_status": "", "hardware_status": ""}
    return {"install_status": "Installed", "operational_status": "Operational",
            "hardware_status": "Installed"}


def cmdb_rows() -> list[dict]:
    rows = []
    for name in CMDB_SERVERS:
        s = SERVERS[name]
        rows.append({
            "name": name,
            "sys_created_on": "2019-03-14 10:22:01",
            **_cmdb_labels(s),
            "ip_address": s.ip,
            "location": "DC-EXAMPLE-1",
            "fqdn": s.fqdn,
            "manufacturer": "VMware",
            "model_id": "VMware Virtual Platform",
            "os": s.os_string,
            "os_version": "2019" if s.os_family == "Windows" else "8.9",
            "short_description": f"Synthetic {s.os_family} server {name}",
            "sys_class_name": "cmdb_ci_win_server" if s.os_family == "Windows"
            else "cmdb_ci_linux_server",
            "owned_by": "dummy.owner",
            "cpu_core_count": str(s.cpus),
            "cpu_count": "1",
            "ram": str(s.ram_gb * 1024),
            "disk_space": str(s.disk_gb),
            "virtual": "true",
            "internet_facing": "false",
            "environment": "Production",
            "dns_domain": DOMAIN,
            "correlation_id": f"CID-{name}",
            "serial_number": s.vmware_serial,
            "asset_tag": f"AT-{name}",
            "business_unit": "Dummy BU",
            "sys_updated_on": "2026-11-30 07:50:00",
            "sys_class_path": "/cmdb_ci/cmdb_ci_server",
            "discovery_source": "Dummy Discovery",
        })
    return rows


def _baas_row(app: tuple, svc: tuple, srv_display: str, srv: Server) -> dict:
    number, app_name, _ = app
    svc_number, svc_name, _ = svc
    operational = srv.status == "operational"
    return {
        "u_business_application_1": app_name,
        "u_business_application_1.number": number,
        "u_business_application_1.operational_status": "Operational",
        "u_business_application_1.install_status": "Installed",
        "u_business_application_1.application_type": "Custom",
        "u_business_application_1.architecture_type": "Monolith",
        "u_business_application_1.short_description": f"Synthetic app {app_name}",
        "u_business_application_1.sys_class_name": "cmdb_ci_business_app",
        "u_rel_business_application_1_service_1.type": "Uses::Used by",
        "u_service_1": svc_name,
        "u_service_1.number": svc_number,
        "u_service_1.service_classification": "Business Service",
        "u_service_1.sys_class_name": "cmdb_ci_service_auto",
        "u_rel_service_1_server_1.type": "Depends on::Used by",
        "u_server_1": srv_display,
        "u_server_1.serial_number": srv.vmware_serial,
        "u_server_1.virtual": "true",
        "u_server_1.hardware_status": "Installed" if operational else "Retired",
        "u_server_1.fqdn": srv.fqdn,
        "u_server_1.environment": "Production",
        "u_server_1.location": "DC-EXAMPLE-1",
        "u_server_1.ip_address": srv.ip,
        "u_server_1.ram": str(srv.ram_gb * 1024),
        "u_server_1.os": srv.os_string,
        "u_server_1.os_version": "2019" if srv.os_family == "Windows" else "8.9",
        "u_server_1.sys_class_name": "cmdb_ci_win_server" if srv.os_family == "Windows"
        else "cmdb_ci_linux_server",
    }


def baas_rows() -> list[dict]:
    app_by_num = {a[0]: a for a in APPS}
    svc_by_num = {s[0]: s for s in SERVICES}
    rows = []
    for svc_number, server_names in SERVICE_SERVERS.items():
        app = app_by_num[svc_by_num[svc_number][2]]
        for name in server_names:
            # uppercase hostname variant for one row
            display = "APPSRV01" if name == "appsrv01" else name
            rows.append(_baas_row(app, svc_by_num[svc_number], display, SERVERS[name]))
    return rows


def visual_rows() -> list[dict]:
    rows = []
    for number, name, _ in APPS:
        svc_numbers = [s[0] for s in SERVICES if s[2] == number]
        rows.append({
            "CLASS": "Application",
            "OID": number,
            "POID": "",
            "Latest_Ref": number,
            "Contains_Ref_List": ";".join(svc_numbers),
            "Name": name,
            "DisplayName": name,
            "Number": number,
            "Environment": "Production",
            "Out of scope": "false",
            "Business Criticality": "Medium",
            "Portfolio": "Dummy Portfolio",
            "DNS Domain": DOMAIN,
            "Architecture Type": "Monolith",
            "IT Application owner": "dummy.app.owner",
            "Resiliency Class": "Tier 3",
        })
    for svc_number, svc_name, app_number in SERVICES:
        rows.append({
            "CLASS": "Business Service",
            "OID": svc_number,
            "POID": app_number,
            "Parents_Ref_List": app_number,
            "Contains_Ref_List": ";".join(f"SRV-{n}" for n in SERVICE_SERVERS[svc_number]),
            "Name": svc_name,
            "DisplayName": svc_name,
            "Number": svc_number,
            "Environment": "Production",
            "Out of scope": "false",
            "DNS Domain": DOMAIN,
        })
    for name in sorted({n for names in SERVICE_SERVERS.values() for n in names}):
        s = SERVERS[name]
        parents = [svc for svc, names in SERVICE_SERVERS.items() if name in names]
        rows.append({
            "CLASS": "Server",
            "OID": f"SRV-{name}",
            "Parents_Ref_List": ";".join(parents),
            "Hostname": s.fqdn,
            "Name": name,
            "DisplayName": name,
            "Environment": "Production",
            "Out of scope": "false",
            "DNS Domain": DOMAIN,
            "Description": f"Synthetic {s.os_family} server",
        })
    return rows


def _rv_row(name: str, rv_ip: str, powered_on: bool) -> dict:
    s = SERVERS[name]
    return {
        "VM": name,
        "Powerstate": "poweredOn" if powered_on else "poweredOff",
        "Template": "False",
        "Config status": "green",
        "DNS Name": "",  # short name only in this export
        "Connection state": "connected",
        "Guest state": "running" if powered_on else "notRunning",
        "Heartbeat": "green" if powered_on else "",
        "CPUs": s.cpus,
        "Memory": s.ram_gb * 1024,
        "NICs": 1,
        "Disks": 1,
        "Total disk capacity MiB": s.disk_gb * 1024,
        "Primary IP Address": rv_ip or s.ip,
        "SMBIOS UUID": s.smbios_uuid,
        "VM UUID": s.vm_uuid,
        "VM ID": f"vm-{1000 + list(SERVERS).index(name)}",
        "VI SDK Server": VCENTER_NAME,
        "VI SDK Server type": "vCenter",
        "VI SDK API Version": "7.0",
        "VI SDK UUID": VCENTER_UUID,
        "OS according to the configuration file": "windows9Server64Guest"
        if s.os_family == "Windows" else "rhel8_64Guest",
        "OS according to the VMware Tools": s.os_string,
        "Datacenter": "DC-EXAMPLE-1",
        "Cluster": "CL-DUMMY-1",
        "Host": ESX_HOST,
        "Folder": "/DC-EXAMPLE-1/vm/Dummy",
        "Resource pool": "Resources",
        "Annotation": "Synthetic fixture",
    }


def rvtools_export_a() -> list[dict]:
    rows = []
    for name in RVTOOLS_EXPORT_A:
        s = SERVERS[name]
        rows.append(_rv_row(name, s.rv_ip, powered_on=s.status != "retired"))
    return rows


def rvtools_export_b() -> list[dict]:
    rows = []
    for name in RVTOOLS_EXPORT_B:
        s = SERVERS[name]
        rows.append(_rv_row(name, s.rv_ip, powered_on=True))
    return rows


# ---------------------------------------------------------------- main


def main() -> None:
    write_xlsx("ARM ServiceNow Data.xlsx", "Sheet1", ARM_H, arm_rows())
    write_csv("BA_AS_Server_No_Filter==DO_NOT_RUN==.csv", BAAS_H, baas_rows())
    write_csv("cmdb_ci_server.csv", CMDB_H, cmdb_rows())
    write_csv("axonius-devices_2026-01-01T00-00-00UTC.csv", AXONIUS_H, axonius_rows())
    write_csv("VISUAL-GROUP.csv", VISUAL_H, visual_rows())
    write_xlsx("rvtools_export_a.xlsx", "vInfo", RVTOOLS_H, rvtools_export_a())
    write_xlsx("rvtools_export_b.xlsx", "vInfo", RVTOOLS_H, rvtools_export_b())


if __name__ == "__main__":
    main()
