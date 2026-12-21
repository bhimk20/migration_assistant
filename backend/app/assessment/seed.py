"""Idempotent bootstrap: templates, rule pack, framework references, users and SYNTHETIC demo portfolio."""

from __future__ import annotations

from app.assessment.auth import hash_password
from app.assessment.config import (
    get_admin_credentials,
    get_demo_user_password,
    get_site_user_credentials,
)
from app.assessment.engine import DEFAULT_POLICY, DEFAULT_RULES
from app.assessment.questionnaires import TEMPLATES
from app.assessment.services import execute_assessment, refresh_status, store_document, upsert_answer
from app.assessment.store import db, logger, new_id, now

SEED_VERSION = 1
TPL_OF = {q["key"]: t["key"] for t in TEMPLATES if t["mode"] == "answers" for q in t["questions"]}

FRAMEWORK_REFS = [
    ("azure", "Microsoft Cloud Adoption Framework", "https://learn.microsoft.com/azure/cloud-adoption-framework/"),
    ("azure", "Azure Well-Architected Framework", "https://learn.microsoft.com/azure/well-architected/"),
    ("aws", "AWS Cloud Adoption Framework", "https://aws.amazon.com/cloud-adoption-framework/"),
    ("aws", "AWS Well-Architected Framework", "https://aws.amazon.com/architecture/well-architected/"),
    ("gcp", "Google Cloud Adoption Framework", "https://cloud.google.com/adoption-framework"),
    ("gcp", "Google Cloud Well-Architected Framework", "https://cloud.google.com/architecture/framework"),
]

COMMON_SEC = {
    "authn_mechanism": "Forms / SAML",
    "identity_provider": "On-premises Active Directory",
    "secrets_management": "Encrypted config file",
    "encryption_at_rest": "Yes",
    "encryption_in_transit": "Yes",
    "tls_version": "TLS 1.2",
    "sast": "No",
    "dependency_scanning": "No",
}
COMMON_OPS = {
    "availability_target": "99.5%",
    "rpo": "4 hours",
    "rto": "8 hours",
    "monitoring_solution": "SCOM",
    "logging_solution": "Splunk",
    "patch_mgmt": "Monthly WSUS",
    "change_mgmt": "ServiceNow CAB",
    "support_hours": "Business hours",
    "k8s_skills": "No",
    "scaling_requirements": "Moderate variability",
}

APPS = [
    {
        "name": "Claims Portal",
        "app_code": "CLM-001",
        "business_unit": "Claims",
        "owner": "J. Martin (SYNTHETIC)",
        "criticality": "Critical",
        "current_hosting": "On-premises",
        "answers": {
            "description": "Customer and broker claims submission portal (SYNTHETIC).",
            "business_capability": "Claims intake",
            "business_criticality": "Critical",
            "app_lifecycle": "Invest",
            "capability_still_required": "Yes",
            "data_classification": "Confidential",
            "concurrent_users": 800,
            "regulatory_requirements": "Provincial insurance privacy regulations",
            "architecture_style": "Three-tier",
            "app_type": "Web application",
            "programming_language": "C#",
            "language_version": "7.3",
            "framework": ".NET Framework",
            "framework_version": "4.7.2",
            "runtime": ".NET Framework 4.7.2",
            "operating_system": "Windows Server",
            "os_version": "2012 R2",
            "web_server": "IIS 8.5",
            "stateful": "Stateful",
            "session_management": "In-process session",
            "filesystem_dependencies": "Yes",
            "os_level_dependencies": "No",
            "source_code_available": "Yes",
            "container_readiness": "Not containerized",
            "installation_mechanism": "Scripted",
            **COMMON_SEC,
            **COMMON_OPS,
        },
        "infra": [
            {
                "server_name": "NSI-CLM-WEB01",
                "environment": "Production",
                "physical_virtual": "Virtual",
                "hypervisor": "VMware vSphere 7",
                "operating_system": "Windows Server",
                "os_version": "2012 R2",
                "vcpu": 4,
                "memory_gb": 16,
                "storage_gb": 200,
                "utilization_pct": 45,
                "datacenter": "Toronto DC1",
            },
            {
                "server_name": "NSI-CLM-SQL01",
                "environment": "Production",
                "physical_virtual": "Virtual",
                "hypervisor": "VMware vSphere 7",
                "operating_system": "Windows Server",
                "os_version": "2012 R2",
                "vcpu": 8,
                "memory_gb": 64,
                "storage_gb": 1000,
                "datacenter": "Toronto DC1",
                "db_hosted": "ClaimsDB",
            },
        ],
        "databases": [
            {
                "db_name": "ClaimsDB",
                "engine": "SQL Server",
                "version": "2014",
                "hosting_location": "On-premises",
                "size_gb": 450,
                "stored_procedures": 140,
                "high_availability": "Always On AG",
            }
        ],
        "network": [
            {
                "source_system": "Claims Portal",
                "destination_system": "Partner Pricing API",
                "direction": "Outbound",
                "protocol": "HTTPS",
                "port": "443",
                "hybrid_link": "VPN",
                "latency_req": "< 50 ms",
            }
        ],
        "deps": [
            {
                "target_name": "Partner Pricing API",
                "target_type": "API",
                "protocol": "HTTPS",
                "port": "443",
                "current_cloud": "AWS",
                "criticality": "High",
                "latency_sensitive": "Yes",
                "classification": "Confirmed",
                "data_exchanged": "Quote and pricing requests",
                "business_purpose": "Real-time claim valuation",
            },
            {
                "target_name": "Claims Integration Broker (Amazon MQ)",
                "target_type": "Message broker",
                "protocol": "AMQP",
                "port": "5671",
                "current_cloud": "AWS",
                "criticality": "High",
                "latency_sensitive": "Yes",
                "classification": "Confirmed",
                "data_exchanged": "Claim events",
            },
        ],
    },
    {
        "name": "Policy Administration Service",
        "app_code": "POL-002",
        "business_unit": "Underwriting",
        "owner": "A. Chen (SYNTHETIC)",
        "criticality": "High",
        "current_hosting": "On-premises",
        "answers": {
            "description": "Policy lifecycle REST API (SYNTHETIC).",
            "business_criticality": "High",
            "app_lifecycle": "Invest",
            "capability_still_required": "Yes",
            "data_classification": "Confidential",
            "architecture_style": "Monolithic",
            "app_type": "API",
            "programming_language": "Java",
            "language_version": "17",
            "framework": "Spring Boot",
            "framework_version": "3.1",
            "runtime": "OpenJDK 17",
            "operating_system": "Linux (RHEL)",
            "os_version": "8.8",
            "stateful": "Stateless",
            "filesystem_dependencies": "No",
            "os_level_dependencies": "No",
            "source_code_available": "Yes",
            "container_readiness": "Not containerized",
            "deployable_services": 1,
            "orchestration_required": "No",
            "middleware": "IBM MQ client",
            **COMMON_SEC,
            **COMMON_OPS,
            "identity_provider": "Entra ID",
            "secrets_management": "HashiCorp Vault",
            "sast": "Yes",
            "dependency_scanning": "Yes",
        },
        "infra": [
            {
                "server_name": "NSI-POL-APP01",
                "environment": "Production",
                "physical_virtual": "Virtual",
                "operating_system": "RHEL",
                "os_version": "8.8",
                "vcpu": 8,
                "memory_gb": 32,
                "storage_gb": 150,
                "utilization_pct": 35,
                "datacenter": "Toronto DC1",
            },
            {
                "server_name": "NSI-POL-ORA01",
                "environment": "Production",
                "physical_virtual": "Physical",
                "operating_system": "Oracle Linux",
                "os_version": "7.9",
                "vcpu": 16,
                "memory_gb": 128,
                "storage_gb": 2000,
                "datacenter": "Toronto DC1",
            },
        ],
        "databases": [
            {
                "db_name": "POLADM",
                "engine": "Oracle",
                "version": "19c",
                "hosting_location": "On-premises",
                "size_gb": 1200,
                "stored_procedures": 320,
                "high_availability": "Data Guard",
            }
        ],
        "network": [
            {
                "source_system": "Policy Administration Service",
                "destination_system": "Mainframe Policy Ledger",
                "direction": "Outbound",
                "protocol": "IBM MQ",
                "port": "1414",
            }
        ],
        "deps": [
            {
                "target_name": "Mainframe Policy Ledger (IBM MQ)",
                "target_type": "Middleware",
                "protocol": "IBM MQ",
                "port": "1414",
                "current_cloud": "On-premises",
                "criticality": "High",
                "latency_sensitive": "No",
                "classification": "Confirmed",
            },
            {
                "target_name": "FileNet Document Store",
                "target_type": "Shared service",
                "protocol": "",
                "port": "",
                "current_cloud": "On-premises",
                "criticality": "Medium",
                "latency_sensitive": "Unknown",
                "classification": "Inferred",
            },
        ],
        "document": (
            "POL-002_architecture_notes_SYNTHETIC.txt",
            "SYNTHETIC DEMO DOCUMENT — Policy Administration architecture notes\n"
            "Application name: Policy Administration Service\n"
            "Programming language: Java\n"
            "Language version: 11\n"
            "Framework: Spring Boot\n"
            "Operating system: Linux (RHEL)\n"
            "Scheduled jobs: Nightly premium recalculation\n"
            "Third-party integrations: Rating engine SaaS\n",
        ),
    },
    {
        "name": "Customer Engagement Hub",
        "app_code": "CEH-003",
        "business_unit": "Digital",
        "owner": "P. Singh (SYNTHETIC)",
        "criticality": "High",
        "current_hosting": "On-premises",
        "answers": {
            "description": "Omnichannel customer engagement microservices (SYNTHETIC).",
            "business_criticality": "High",
            "app_lifecycle": "Invest",
            "capability_still_required": "Yes",
            "data_classification": "Confidential",
            "architecture_style": "Microservices",
            "app_type": "API",
            "programming_language": "C#",
            "language_version": "12",
            "framework": "ASP.NET Core",
            "framework_version": ".NET 8",
            "runtime": ".NET 8",
            "operating_system": "Linux (Ubuntu)",
            "os_version": "22.04",
            "stateful": "Stateless",
            "filesystem_dependencies": "No",
            "os_level_dependencies": "No",
            "source_code_available": "Yes",
            "container_readiness": "Containerized",
            "kubernetes_readiness": "Helm charts available",
            "deployable_services": 6,
            "orchestration_required": "Yes",
            "cicd_tools": "Azure DevOps",
            **COMMON_SEC,
            **COMMON_OPS,
            "identity_provider": "Entra ID",
            "secrets_management": "Azure Key Vault",
            "sast": "Yes",
            "dependency_scanning": "Yes",
            "k8s_skills": "Yes",
            "scaling_requirements": "Highly elastic",
            "monitoring_solution": "Azure Monitor",
        },
        "infra": [
            {
                "server_name": "NSI-CEH-K3S01",
                "environment": "Production",
                "physical_virtual": "Virtual",
                "operating_system": "Ubuntu",
                "os_version": "22.04",
                "vcpu": 16,
                "memory_gb": 64,
                "storage_gb": 500,
                "utilization_pct": 60,
                "datacenter": "Toronto DC2",
            }
        ],
        "databases": [
            {
                "db_name": "engagement",
                "engine": "PostgreSQL",
                "version": "15",
                "hosting_location": "On-premises",
                "size_gb": 120,
                "stored_procedures": 5,
            }
        ],
        "network": [],
        "deps": [
            {
                "target_name": "Azure Service Bus",
                "target_type": "Message broker",
                "protocol": "AMQP",
                "port": "5671",
                "current_cloud": "Azure",
                "criticality": "High",
                "latency_sensitive": "No",
                "classification": "Confirmed",
            },
            {
                "target_name": "Microsoft Entra ID",
                "target_type": "Authentication",
                "protocol": "OIDC",
                "port": "443",
                "current_cloud": "Azure",
                "criticality": "High",
                "latency_sensitive": "No",
                "classification": "Confirmed",
            },
            {
                "target_app": "CLM-001",
                "target_type": "Application",
                "protocol": "HTTPS",
                "port": "443",
                "criticality": "Medium",
                "latency_sensitive": "No",
                "classification": "Inferred",
            },
        ],
    },
    {
        "name": "Actuarial Modeling Suite",
        "app_code": "ACT-004",
        "business_unit": "Finance",
        "owner": "R. Dubois (SYNTHETIC)",
        "criticality": "Medium",
        "current_hosting": "On-premises",
        "answers": {
            "description": "Vendor actuarial modelling package (SYNTHETIC).",
            "business_criticality": "Medium",
            "app_lifecycle": "Maintain",
            "capability_still_required": "Yes",
            "data_classification": "Internal",
            "architecture_style": "Client-server",
            "app_type": "Desktop",
            "programming_language": "Visual Basic 6",
            "language_version": "VB6",
            "operating_system": "Windows Server",
            "os_version": "2008 R2",
            "installation_mechanism": "Vendor installer",
            "os_level_dependencies": "Yes",
            "source_code_available": "No",
            "container_readiness": "Not containerized",
            "stateful": "Stateful",
            "vendor_support_status": "Extended support",
            "licensing_constraints": "Licence bound to host MAC address; vendor approval needed for re-hosting.",
            **COMMON_SEC,
            **COMMON_OPS,
        },
        "infra": [
            {
                "server_name": "NSI-ACT-APP01",
                "environment": "Production",
                "physical_virtual": "Virtual",
                "operating_system": "Windows Server",
                "os_version": "2008 R2",
                "vcpu": 4,
                "memory_gb": 32,
                "storage_gb": 300,
                "datacenter": "Toronto DC1",
            }
        ],
        "databases": [
            {
                "db_name": "ACTMODEL",
                "engine": "SQL Server",
                "version": "2008 R2",
                "hosting_location": "On-premises",
                "size_gb": 80,
            }
        ],
        "network": [],
        "deps": [],
    },
    {
        "name": "Legacy Fax Gateway",
        "app_code": "FAX-005",
        "business_unit": "Operations",
        "owner": "M. Lopez (SYNTHETIC)",
        "criticality": "Low",
        "current_hosting": "On-premises",
        "answers": {
            "description": "Inbound fax to document gateway (SYNTHETIC).",
            "business_criticality": "Low",
            "app_lifecycle": "Obsolete",
            "capability_still_required": "No",
            "replacement_available": "Yes",
            "retirement_plans": "Replaced by digital intake in Customer Engagement Hub; sponsor sign-off pending.",
            "data_classification": "Internal",
            "architecture_style": "Monolithic",
            "app_type": "Batch",
            "programming_language": "C++",
            "language_version": "C++03",
            "operating_system": "Windows Server",
            "os_version": "2012",
            "source_code_available": "No",
            "container_readiness": "Not containerized",
            "stateful": "Stateful",
            **COMMON_SEC,
            **COMMON_OPS,
        },
        "infra": [
            {
                "server_name": "NSI-FAX-01",
                "environment": "Production",
                "physical_virtual": "Physical",
                "operating_system": "Windows Server",
                "os_version": "2012",
                "vcpu": 2,
                "memory_gb": 8,
                "storage_gb": 100,
                "datacenter": "Toronto DC1",
            }
        ],
        "databases": [],
        "network": [],
        "deps": [],
    },
    {
        "name": "Field Inspection Tracker",
        "app_code": "FIT-006",
        "business_unit": "Claims",
        "owner": "",
        "criticality": "Medium",
        "current_hosting": "On-premises",
        "answers": {"business_criticality": "Medium", "programming_language": "PHP"},
        "infra": [],
        "databases": [],
        "network": [],
        "deps": [],
    },
]


async def seed_reference() -> None:
    for i, t in enumerate(TEMPLATES):
        if not await db.questionnaire_templates.find_one({"key": t["key"]}):
            await db.questionnaire_templates.insert_one(
                {
                    "id": t["key"],
                    "key": t["key"],
                    "name": t["name"],
                    "mode": t["mode"],
                    "order": i,
                    "current_version": 1,
                }
            )
            await db.questionnaire_versions.insert_one(
                {
                    "id": new_id("qv_"),
                    "template_key": t["key"],
                    "version": 1,
                    "questions": t["questions"],
                    "notes": "Initial standard template",
                    "created_at": now(),
                    "created_by": "system",
                }
            )
    if not await db.assessment_rule_packs.find_one({}):
        await db.assessment_rule_packs.insert_one(
            {
                "id": new_id("rp_"),
                "version": 1,
                "active": True,
                "rules": DEFAULT_RULES,
                "notes": "Default AMIP rule pack",
                "created_at": now(),
                "created_by": "system",
            }
        )
    if not await db.framework_references.find_one({}):
        await db.framework_references.insert_many(
            [{"id": new_id("fw_"), "provider": p, "name": n, "url": u} for p, n, u in FRAMEWORK_REFS]
        )


async def ensure_user(
    email: str, name: str, role: str, program_ids: list[str], password: str
) -> None:
    admin_email, _ = get_admin_credentials()
    if not await db.users.find_one({"email": email}):
        await db.users.insert_one(
            {
                "id": new_id("usr_"),
                "email": email,
                "name": name,
                "role": role,
                "program_ids": program_ids,
                "active": True,
                "password_hash": hash_password(password),
                "created_at": now(),
                "synthetic": email != admin_email.lower(),
            }
        )


async def apply_credentials_v2() -> None:
    if await db.seed_meta.find_one({"id": "credentials_v2"}):
        return
    admin_email, admin_pw = get_admin_credentials()
    site_email, site_pw = get_site_user_credentials()
    await db.users.update_one(
        {"email": admin_email.lower()},
        {"$set": {"password_hash": hash_password(admin_pw), "failed_logins": 0, "locked_until": None}},
    )
    prog = await db.migration_programs.find_one({"program_code": "NSI-CM-01"}, {"_id": 0, "id": 1})
    await ensure_user(
        site_email.lower(),
        "Site User",
        "solution_architect",
        [prog["id"]] if prog else [],
        site_pw,
    )
    await db.seed_meta.insert_one({"id": "credentials_v2", "at": now()})


async def seed_demo() -> None:
    db.init_schema()
    await seed_reference()
    admin_email, admin_pw = get_admin_credentials()
    await ensure_user(admin_email.lower(), "Platform Administrator", "platform_admin", [], admin_pw)
    if await db.seed_meta.find_one({"id": "demo", "version": SEED_VERSION}):
        await apply_credentials_v2()
        return
    admin = await db.users.find_one({"email": admin_email.lower()}, {"_id": 0})
    assert admin is not None
    p1 = {
        "id": new_id("prg_"),
        "name": "SYNTHETIC — Northstar Insurance Cloud Migration",
        "program_code": "NSI-CM-01",
        "business_unit": "Insurance Practice",
        "organization": "Northstar Insurance (SYNTHETIC)",
        "description": "Synthetic demonstration program. Not real customer data.",
        "source_environment": "On-premises VMware, Toronto DC1/DC2",
        "target_cloud_preferences": ["azure", "aws"],
        "cloud_policy_profile": "Azure-first, affinity-aware, PaaS-first",
        "landing_zone_availability": "Azure and AWS landing zones available",
        "approved_regions": "Canada Central, Canada East, ca-central-1",
        "preferred_platform_services": "AKS, App Service, Container Apps",
        "security_standards": "CIS benchmarks, TLS 1.2+",
        "compliance_requirements": "Canadian data residency",
        "architecture_standards": "TCS reference architecture (SYNTHETIC)",
        "technical_contacts": "cloud-arch@northstar.example",
        "status": "Active",
        "synthetic": True,
        "created_at": now(),
        "created_by": "system",
    }
    p2 = {
        **p1,
        "id": new_id("prg_"),
        "name": "SYNTHETIC — Harbor Retail Modernization",
        "program_code": "HRM-02",
        "organization": "Harbor Retail (SYNTHETIC)",
        "cloud_policy_profile": "GCP-first",
        "approved_regions": "us-central1",
        "compliance_requirements": "PCI DSS",
    }
    await db.migration_programs.insert_many([dict(p1), dict(p2)])
    pol1 = {
        **DEFAULT_POLICY,
        "landing_zones": {"azure": True, "aws": True, "gcp": False},
        "mandatory_landing_zone": True,
        "data_residency": "Canada",
        "approved_regions": {
            "azure": ["canadacentral", "canadaeast"],
            "aws": ["ca-central-1"],
            "gcp": ["northamerica-northeast1"],
        },
        "existing_investments": {
            "azure": "Enterprise Agreement and Azure landing zone",
            "aws": "Partner integration workloads",
            "gcp": "",
        },
        "mandatory_security_services": ["Microsoft Defender for Cloud / AWS Security Hub"],
        "required_encryption": "Platform-managed keys minimum; CMK for Restricted data",
    }
    pol2 = {
        **DEFAULT_POLICY,
        "provider_priority": ["gcp", "azure", "aws"],
        "landing_zones": {"azure": False, "aws": False, "gcp": True},
    }
    for p, pol in [(p1, pol1), (p2, pol2)]:
        await db.customer_cloud_policies.insert_one(
            {
                "id": f"pol_{p['id']}",
                "program_id": p["id"],
                "policy": pol,
                "version": 1,
                "updated_at": now(),
                "updated_by": "system",
            }
        )
    pw = get_demo_user_password()
    for email, name, role in [
        ("lead@amip.demo", "Demo Migration Lead", "migration_lead"),
        ("architect@amip.demo", "Demo Solution Architect", "solution_architect"),
        ("sme@amip.demo", "Demo Application SME", "app_sme"),
        ("reviewer@amip.demo", "Demo Reviewer", "reviewer"),
        ("readonly@amip.demo", "Demo Read Only", "read_only"),
    ]:
        await ensure_user(email, name, role, [p1["id"]], pw)
    await ensure_user("lead2@amip.demo", "Demo Lead (Harbor only)", "migration_lead", [p2["id"]], pw)
    by_code: dict[str, tuple[dict, dict]] = {}
    extra = {
        "name": "Store Inventory Service",
        "app_code": "INV-101",
        "business_unit": "Retail Ops",
        "owner": "SYNTHETIC",
        "criticality": "High",
        "current_hosting": "GCP",
        "program": p2,
        "answers": {"business_criticality": "High", "programming_language": "Go"},
        "infra": [],
        "databases": [],
        "network": [],
        "deps": [],
    }
    for spec in [*APPS, extra]:
        prog = spec.get("program", p1)
        app = {
            "id": new_id("app_"),
            "program_id": prog["id"],
            "name": spec["name"],
            "app_code": spec["app_code"],
            "business_unit": spec["business_unit"],
            "owner": spec["owner"],
            "description": spec["answers"].get("description", ""),
            "criticality": spec["criticality"],
            "current_hosting": spec["current_hosting"],
            "tags": ["SYNTHETIC"],
            "status": "Draft",
            "technology": None,
            "disposition": None,
            "target_cloud": None,
            "human_disposition": None,
            "latest_run_id": None,
            "completeness_pct": 0,
            "assignees": [],
            "lifecycle_stage": "assessment",
            "synthetic": True,
            "created_at": now(),
            "created_by": "system",
            "dependency_count": 0,
        }
        await db.applications.insert_one(dict(app))
        by_code[spec["app_code"]] = (app, spec)
        base = {
            "app_name": spec["name"],
            "app_code": spec["app_code"],
            "business_unit": spec["business_unit"],
            "business_owner": spec["owner"],
        }
        for k, v in {**base, **spec["answers"]}.items():
            if v not in ("", None):
                await upsert_answer(
                    app,
                    TPL_OF[k],
                    k,
                    v,
                    admin,
                    "user_provided",
                    "validated",
                    [{"document_name": "SYNTHETIC questionnaire workshop", "location": "Workshop notes (synthetic)"}],
                )
        for kind, coll, src in [
            ("infra", "infrastructure_components", "inventory_discovered"),
            ("databases", "databases", "user_provided"),
            ("network", "network_flows", "user_provided"),
        ]:
            for r in spec[kind]:
                await db[coll].insert_one(
                    {
                        "id": new_id("rec_"),
                        "app_id": app["id"],
                        "program_id": prog["id"],
                        **r,
                        "source_type": src,
                        "validation_status": "validated",
                        "evidence": [{"document_name": "SYNTHETIC CMDB extract", "location": "Synthetic"}],
                        "updated_by": "system",
                        "updated_at": now(),
                    }
                )
    for _code, (app, spec) in by_code.items():
        for d_raw in spec["deps"]:
            d = dict(d_raw)
            tgt = by_code.get(d.pop("target_app", None))
            await db.application_dependencies.insert_one(
                {
                    "id": new_id("dep_"),
                    "program_id": app["program_id"],
                    "source_app_id": app["id"],
                    "target_app_id": tgt[0]["id"] if tgt else None,
                    "target_name": tgt[0]["name"] if tgt else d.pop("target_name"),
                    "direction": "Outbound",
                    "data_exchanged": "",
                    "business_purpose": "",
                    "hosting_environment": "",
                    "target_cloud": "",
                    "evidence": "SYNTHETIC workshop",
                    "validation_status": "validated",
                    "current_cloud": tgt[0]["current_hosting"] if tgt else d.pop("current_cloud", "Unknown"),
                    **{k: v for k, v in d.items() if k not in ("target_name", "current_cloud")},
                    "updated_by": "system",
                    "updated_at": now(),
                }
            )
    for _code, (app, spec) in by_code.items():
        n = await db.application_dependencies.count_documents(
            {"$or": [{"source_app_id": app["id"]}, {"target_app_id": app["id"]}]}
        )
        await db.applications.update_one({"id": app["id"]}, {"$set": {"dependency_count": n}})
        if spec.get("document"):
            fname, text = spec["document"]
            await store_document(app["program_id"], app["id"], "application", fname, text.encode(), admin)
        await refresh_status(app["id"])
    for code in ["CLM-001", "POL-002", "CEH-003", "ACT-004", "FAX-005", "FIT-006"]:
        app = await db.applications.find_one({"id": by_code[code][0]["id"]}, {"_id": 0})
        assert app is not None
        await execute_assessment(app, admin)
    await db.seed_meta.insert_one({"id": "demo", "version": SEED_VERSION, "at": now()})
    await apply_credentials_v2()
    logger.info("SYNTHETIC demo data seeded")
