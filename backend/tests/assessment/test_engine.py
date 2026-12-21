"""Engine acceptance scenarios (pure, no database). Run: pytest tests/assessment -q"""

from app.assessment.engine import DEFAULT_POLICY, run_assessment

LABELS = {}
QUESTIONS = [
    {"key": k, "required": True}
    for k in [
        "business_criticality",
        "app_lifecycle",
        "capability_still_required",
        "data_classification",
        "architecture_style",
        "app_type",
        "programming_language",
        "operating_system",
        "os_version",
        "source_code_available",
        "container_readiness",
        "stateful",
        "rto",
        "rpo",
    ]
]
BASE = {
    "business_criticality": "High",
    "app_lifecycle": "Invest",
    "capability_still_required": "Yes",
    "data_classification": "Internal",
    "architecture_style": "Monolithic",
    "app_type": "API",
    "programming_language": "Java",
    "language_version": "17",
    "framework": "Spring Boot",
    "operating_system": "Linux",
    "os_version": "RHEL 8",
    "source_code_available": "Yes",
    "container_readiness": "Not containerized",
    "stateful": "Stateless",
    "filesystem_dependencies": "No",
    "os_level_dependencies": "No",
    "rto": "4h",
    "rpo": "1h",
}
INFRA = [
    {
        "id": "s1",
        "server_name": "srv1",
        "operating_system": "Linux",
        "os_version": "RHEL 8",
        "vcpu": 4,
        "memory_gb": 16,
        "storage_gb": 100,
    }
]


def ctx(answers, deps=None, policy=None, infra=INFRA, conflicts=None):
    app = {"id": "a1", "name": "App", "program_id": "p1"}
    return {
        "app": app,
        "answers": {
            k: {"value": v, "source_type": "user_provided", "validation_status": "validated"}
            for k, v in answers.items()
        },
        "labels": LABELS,
        "questions": QUESTIONS,
        "infra": infra,
        "databases": [],
        "network": [],
        "dependencies": deps or [],
        "program_dependencies": deps or [],
        "program_apps": {"a1": app},
        "policy": {**DEFAULT_POLICY, **(policy or {})},
        "rules": None,
        "conflicts": conflicts or [],
        "documents_count": 0,
    }


def dep(cloud, crit="High", latency="Yes"):
    return {
        "id": "d1",
        "source_app_id": "a1",
        "target_app_id": None,
        "target_name": "Svc",
        "target_type": "API",
        "protocol": "HTTPS",
        "port": "443",
        "current_cloud": cloud,
        "criticality": crit,
        "latency_sensitive": latency,
        "classification": "Confirmed",
    }


def test_aws_affinity_outweighs_default_azure():
    r = run_assessment(
        ctx(BASE, deps=[dep("AWS")], policy={"landing_zones": {"azure": True, "aws": True, "gcp": False}})
    )
    assert r["agents"]["cloud"]["preferred"] == "aws"


def test_no_affinity_azure_strategic():
    r = run_assessment(
        ctx(BASE, policy={"landing_zones": {"azure": True, "aws": False, "gcp": False}})
    )
    assert r["agents"]["cloud"]["preferred"] == "azure"


def test_aks_first_but_app_service_selected():
    r = run_assessment(ctx(BASE))
    plat = r["agents"]["platform"]
    assert plat["evaluated"][0]["category"] == "kubernetes" and not plat["evaluated"][0]["eligible"]
    assert plat["selected"]["service"] == "Azure App Service"


def test_kubernetes_justified_for_microservices():
    a = {
        **BASE,
        "architecture_style": "Microservices",
        "container_readiness": "Containerized",
        "deployable_services": 6,
        "orchestration_required": "Yes",
        "scaling_requirements": "Highly elastic",
        "k8s_skills": "Yes",
    }
    assert run_assessment(ctx(a))["agents"]["platform"]["selected"]["service"] == "AKS"


def test_legacy_app_remains_on_iaas():
    a = {
        **BASE,
        "app_type": "Desktop",
        "programming_language": "Visual Basic 6",
        "language_version": "VB6",
        "framework": "",
        "operating_system": "Windows Server",
        "os_version": "2008 R2",
        "installation_mechanism": "Vendor installer",
        "os_level_dependencies": "Yes",
        "source_code_available": "No",
    }
    r = run_assessment(ctx(a))
    assert r["agents"]["disposition"]["primary"] == "Rehost"
    assert r["agents"]["platform"]["selected"]["category"] == "iaas"


def test_insufficient_information_needs_information():
    r = run_assessment(ctx({"programming_language": "PHP"}, infra=[]))
    assert r["agents"]["disposition"]["primary"] == "NEEDS_INFORMATION"
    assert r["agents"]["disposition"]["missing_information"]


def test_contradiction_on_mandatory_field_blocks_disposition():
    c = [
        {
            "question_key": "operating_system",
            "label": "Operating system",
            "existing_value": "Linux",
            "extracted_value": "Windows",
        }
    ]
    assert run_assessment(ctx(BASE, conflicts=c))["agents"]["disposition"]["primary"] == "NEEDS_INFORMATION"


def test_hard_restriction_overrides_preference():
    r = run_assessment(
        ctx(
            BASE,
            deps=[dep("AWS")],
            policy={"cloud_mode": "single_cloud_mandatory", "mandated_provider": "azure"},
        )
    )
    assert r["agents"]["cloud"]["preferred"] == "azure"
    assert not r["agents"]["cloud"]["providers"]["aws"]["eligible"]


def test_prohibited_service_skipped():
    a = {**BASE, "container_readiness": "Containerized"}
    r = run_assessment(ctx(a, policy={"prohibited_services": ["Azure App Service"]}))
    assert r["agents"]["platform"]["selected"]["service"] != "Azure App Service"


def test_retire_obsolete():
    a = {
        **BASE,
        "capability_still_required": "No",
        "replacement_available": "Yes",
        "app_lifecycle": "Obsolete",
    }
    assert run_assessment(ctx(a))["agents"]["disposition"]["primary"] == "Retire"


def test_missing_container_readiness_not_assumed():
    a = {k: v for k, v in BASE.items() if k != "container_readiness"}
    r = run_assessment(ctx(a))
    assert r["agents"]["technical"]["container_suitability"]["status"] in (
        "Not assessed",
        "Partially assessed",
    )
