"""AMIP assessment orchestration: deterministic, explainable, evidence-linked agents (rule engine v1).
Agents never treat missing data as absence and never mark approval."""
import re

ENGINE_VERSION = "AMIP rule engine 1.0 (deterministic; no external AI processing)"
PROVIDERS = ["azure", "aws", "gcp"]
PROVIDER_LABEL = {"azure": "Azure", "aws": "AWS", "gcp": "GCP"}
CATEGORIES = {"kubernetes": "Managed Kubernetes", "app_paas": "Application PaaS",
              "container_paas": "Serverless containers", "iaas": "IaaS virtual machines"}
MISSING_STR = {"", "Unknown / To Be Confirmed", "Unknown", "TBC"}


def is_missing(v):
    return v is None or v == [] or (isinstance(v, str) and v.strip() in MISSING_STR)

DEFAULT_RULES = {
    "mandatory_fields": {
        "general": ["business_criticality", "app_lifecycle", "capability_still_required", "data_classification"],
        "application": ["architecture_style", "app_type", "programming_language", "operating_system", "os_version",
                        "source_code_available", "container_readiness", "stateful"],
        "operations": ["rto", "rpo"],
    },
    "require_infrastructure_record": True,
    "legacy_os_patterns": ["2003", "2008", "2012", "rhel 5", "rhel 6", "centos 6", "windows xp", "windows 7", "aix", "solaris", "hp-ux"],
    "legacy_runtime_patterns": [".net framework 2", ".net framework 3", "java 6", "java 7", "java 1.6", "java 1.7", "vb6",
                                "visual basic 6", "php 5", "python 2", "classic asp", "powerbuilder", "delphi"],
    "modern_runtime_patterns": [".net 6", ".net 7", ".net 8", ".net 9", ".net core", "java 11", "java 17", "java 21",
                                "node", "python 3", "golang", "go 1"],
    "paas_runtime_support": {"azure": ["dotnetfw", "dotnet", "java", "node", "python", "php"],
                             "aws": ["dotnetfw", "dotnet", "java", "node", "python", "php", "go"],
                             "gcp": ["dotnet", "java", "node", "python", "php", "go"]},
    "k8s_min_criteria": 4,
    "k8s_min_services": 3,
    "disposition_min_score": 0.5,
    "eol_db_patterns": ["sql server 2008", "sql server 2012", "sql server 2014", "oracle 11", "oracle 12", "mysql 5.6", "postgresql 9"],
    "db_targets": {
        "sql server": {"azure": ["Azure SQL Managed Instance", "Azure SQL Database", "SQL Server on Azure VMs"],
                       "aws": ["Amazon RDS for SQL Server", "SQL Server on Amazon EC2"], "gcp": ["Cloud SQL for SQL Server"]},
        "oracle": {"azure": ["Oracle Database@Azure", "Oracle on Azure VMs"], "aws": ["Amazon RDS for Oracle", "Oracle on Amazon EC2"],
                   "gcp": ["Oracle Database@Google Cloud", "Bare Metal Solution"]},
        "postgres": {"azure": ["Azure Database for PostgreSQL"], "aws": ["Amazon RDS / Aurora PostgreSQL"], "gcp": ["Cloud SQL / AlloyDB for PostgreSQL"]},
        "mysql": {"azure": ["Azure Database for MySQL"], "aws": ["Amazon RDS / Aurora MySQL"], "gcp": ["Cloud SQL for MySQL"]},
    },
    "platform_catalog": {
        "azure": {"kubernetes": "AKS", "app_paas": "Azure App Service", "container_paas": "Azure Container Apps", "iaas": "Azure Virtual Machines"},
        "aws": {"kubernetes": "Amazon EKS", "app_paas": "AWS Elastic Beanstalk", "container_paas": "Amazon ECS on Fargate", "iaas": "Amazon EC2"},
        "gcp": {"kubernetes": "Google GKE", "app_paas": "Google App Engine", "container_paas": "Google Cloud Run", "iaas": "Compute Engine"},
    },
}

DEFAULT_POLICY = {
    "provider_priority": ["azure", "aws", "gcp"], "cloud_mode": "multi_cloud_allowed", "mandated_provider": None,
    "prohibited_providers": [], "group_rules": [], "affinity_enabled": True,
    "platform_preference": ["kubernetes", "app_paas", "container_paas", "iaas"],
    "approved_services": [], "prohibited_services": [],
    "approved_regions": {"azure": [], "aws": [], "gcp": []}, "data_residency": "",
    "landing_zones": {"azure": False, "aws": False, "gcp": False}, "mandatory_landing_zone": False,
    "required_encryption": "", "network_restrictions": "", "mandatory_security_services": [],
    "required_backup_policy": "", "mandatory_identity_controls": "",
    "existing_investments": {"azure": "", "aws": "", "gcp": ""}, "cost_information": "",
    "weights": {"technical": 25, "affinity": 30, "platform": 20, "business": 25},
}

FRAMEWORKS = {
    "azure": {"adoption": "Microsoft Cloud Adoption Framework (CAF)", "wellarchitected": "Azure Well-Architected Framework"},
    "aws": {"adoption": "AWS Cloud Adoption Framework (AWS CAF)", "wellarchitected": "AWS Well-Architected Framework"},
    "gcp": {"adoption": "Google Cloud Adoption Framework", "wellarchitected": "Google Cloud Well-Architected Framework"},
}


class Ctx:
    def __init__(self, c):
        self.__dict__.update(c)
        self.rules = {**DEFAULT_RULES, **(c.get("rules") or {})}
        self.policy = {**DEFAULT_POLICY, **(c.get("policy") or {})}
        self.log = []

    def v(self, key):
        a = self.answers.get(key)
        val = a.get("value") if a else None
        return None if is_missing(val) else val

    def s(self, key):
        val = self.v(key)
        return " ".join(map(str, val)).lower() if isinstance(val, list) else str(val or "").lower()

    def ref(self, key):
        a = self.answers.get(key) or {}
        return {"kind": "answer", "field": key, "label": self.labels.get(key, key), "value": a.get("value"),
                "source_type": a.get("source_type"), "validation_status": a.get("validation_status"),
                "evidence": a.get("evidence", [])}

    def note(self, agent, msg):
        self.log.append({"agent": agent, "message": msg})


def C(name, status, evidence=None, note=""):
    return {"criterion": name, "status": status, "evidence": evidence or [], "note": note}


def yn(ctx, key, want="Yes"):
    val = ctx.v(key)
    if val is None:
        return "unknown"
    return "met" if str(val) == want else "not_met"


def runtime_profile(ctx):
    rt = " ".join(ctx.s(k) for k in ["programming_language", "language_version", "framework", "framework_version", "runtime", "runtime_version"])
    os_s = f"{ctx.s('operating_system')} {ctx.s('os_version')}"
    fam = None
    if ".net framework" in rt or "vb6" in rt or "classic asp" in rt:
        fam = "dotnetfw"
    elif ".net" in rt or "c#" in rt:
        fam = "dotnet"
    elif "java" in rt or "spring" in rt:
        fam = "java"
    elif "node" in rt or "javascript" in rt or "typescript" in rt:
        fam = "node"
    elif "python" in rt:
        fam = "python"
    elif "php" in rt:
        fam = "php"
    elif "golang" in rt or re.search(r"\bgo\b", rt):
        fam = "go"
    legacy_rt = any(p in rt for p in ctx.rules["legacy_runtime_patterns"])
    legacy_os = any(p in os_s for p in ctx.rules["legacy_os_patterns"]) and bool(os_s.strip())
    modern = any(p in rt for p in ctx.rules["modern_runtime_patterns"])
    return {"runtime_text": rt.strip(), "os_text": os_s.strip(), "family": "legacy" if legacy_rt else fam,
            "legacy_runtime": legacy_rt, "legacy_os": legacy_os, "modern_runtime": modern,
            "windows": "windows" in os_s, "known": bool(rt.strip())}


# ---------------- Agent 1: Discovery ----------------
def discovery_agent(ctx):
    missing = []
    for tkey, keys in ctx.rules["mandatory_fields"].items():
        for k in keys:
            if ctx.v(k) is None:
                missing.append({"template_key": tkey, "field": k, "label": ctx.labels.get(k, k)})
    if ctx.rules.get("require_infrastructure_record") and not ctx.infra:
        missing.append({"template_key": "infrastructure", "field": "infrastructure_record", "label": "At least one infrastructure inventory record"})
    by_source, unvalidated = {}, 0
    for a in ctx.answers.values():
        if is_missing(a.get("value")):
            continue
        by_source[a.get("source_type", "user_provided")] = by_source.get(a.get("source_type", "user_provided"), 0) + 1
        if a.get("validation_status") != "validated":
            unvalidated += 1
    req_total = sum(1 for q in ctx.questions if q["required"])
    req_answered = sum(1 for q in ctx.questions if q["required"] and ctx.v(q["key"]) is not None)
    completeness = round(100 * req_answered / req_total) if req_total else 0
    conflicts = [{"field": c["question_key"], "label": c.get("label"), "existing_value": c.get("existing_value"),
                  "extracted_value": c.get("extracted_value"), "document": c.get("document_name"), "location": c.get("location")}
                 for c in ctx.conflicts]
    ctx.note("discovery", f"Required completeness {completeness}% ({req_answered}/{req_total}); {len(missing)} mandatory gaps; {len(conflicts)} unresolved conflicts.")
    return {"completeness_pct": completeness, "required_answered": req_answered, "required_total": req_total,
            "missing_mandatory": missing, "conflicts": conflicts, "answers_by_source": by_source,
            "unvalidated_answers": unvalidated, "documents_processed": ctx.documents_count}


# ---------------- Agent 2: Infrastructure ----------------
def infrastructure_agent(ctx):
    servers, concerns = [], []
    tot = {"vcpu": 0, "memory_gb": 0, "storage_gb": 0}
    for s in ctx.infra:
        os_s = f"{s.get('operating_system', '')} {s.get('os_version', '')}".lower()
        legacy = any(p in os_s for p in ctx.rules["legacy_os_patterns"])
        for k in tot:
            try:
                tot[k] += float(s.get(k) or 0)
            except (TypeError, ValueError):
                pass
        if legacy:
            concerns.append({"severity": "high", "title": f"{s.get('server_name')}: end-of-support operating system",
                             "detail": f"{s.get('operating_system')} {s.get('os_version', '')} is out of mainstream support; limits PaaS options and may need extended security updates or rehost.",
                             "evidence": [{"kind": "infrastructure", "id": s["id"], "label": s.get("server_name"), "source_type": s.get("source_type")}]})
        servers.append({"id": s["id"], "server_name": s.get("server_name"), "environment": s.get("environment"),
                        "os": f"{s.get('operating_system', '')} {s.get('os_version', '')}".strip(), "vcpu": s.get("vcpu"),
                        "memory_gb": s.get("memory_gb"), "storage_gb": s.get("storage_gb"), "utilization_pct": s.get("utilization_pct"),
                        "legacy_os": legacy, "source_type": s.get("source_type"), "validation_status": s.get("validation_status")})
    if ctx.infra and not any(s.get("utilization_pct") not in (None, "") for s in ctx.infra):
        concerns.append({"severity": "medium", "title": "No measured utilisation", "detail": "Sizing is based on allocated capacity only; right-sizing requires utilisation data.", "evidence": []})
    if not ctx.infra:
        concerns.append({"severity": "high", "title": "No infrastructure inventory", "detail": "Hosting servers are not recorded; compute and storage requirements cannot be assessed.", "evidence": []})
    ctx.note("infrastructure", f"{len(servers)} servers analysed; totals {tot}.")
    return {"servers": servers, "totals": tot, "os_list": sorted({s["os"] for s in servers if s["os"]}), "concerns": concerns}


# ---------------- Agent 3: Dependency ----------------
def _dep_cloud(ctx, d):
    if d.get("target_app_id") and d["target_app_id"] in ctx.program_apps and d.get("source_app_id") == ctx.app["id"]:
        return ctx.program_apps[d["target_app_id"]].get("current_hosting") or d.get("current_cloud")
    if d.get("source_app_id") and d["source_app_id"] != ctx.app["id"] and d["source_app_id"] in ctx.program_apps:
        return ctx.program_apps[d["source_app_id"]].get("current_hosting") or d.get("current_cloud")
    return d.get("current_cloud")


def dependency_agent(ctx):
    app_id = ctx.app["id"]
    up, down, incomplete = [], [], []
    for d in ctx.dependencies:
        outbound = (d.get("source_app_id") == app_id) != (d.get("direction") == "Inbound")
        own = d.get("source_app_id") == app_id
        item = {"id": d["id"], "name": d.get("target_name") if own else ctx.program_apps.get(d.get("source_app_id"), {}).get("name", d.get("source_app_id")),
                "type": d.get("target_type"), "direction": "downstream" if outbound else "upstream", "protocol": d.get("protocol"),
                "port": d.get("port"), "criticality": d.get("criticality"), "latency_sensitive": d.get("latency_sensitive"),
                "cloud": _dep_cloud(ctx, d), "classification": d.get("classification"), "validation_status": d.get("validation_status")}
        (down if outbound else up).append(item)
        if d.get("classification") != "Confirmed" or not d.get("protocol") or not d.get("port"):
            incomplete.append(item)
    adj = {}
    for d in ctx.program_dependencies:
        if d.get("target_app_id") and (d.get("criticality") == "High" or d.get("latency_sensitive") == "Yes"):
            adj.setdefault(d["source_app_id"], set()).add(d["target_app_id"])
            adj.setdefault(d["target_app_id"], set()).add(d["source_app_id"])
    group, stack = {app_id}, [app_id]
    while stack:
        for n in adj.get(stack.pop(), set()):
            if n not in group:
                group.add(n)
                stack.append(n)
    group_names = [ctx.program_apps[g]["name"] for g in group if g in ctx.program_apps and g != app_id]
    critical_ext = [x for x in down + up if x["criticality"] == "High" or x["latency_sensitive"] == "Yes"]
    notes = []
    if not ctx.dependencies:
        notes.append("No dependencies recorded. This is treated as UNKNOWN, not as 'no dependencies'.")
    if group_names:
        notes.append(f"Affinity group: consider migrating together with {', '.join(group_names)} (critical or latency-sensitive links).")
    ctx.note("dependency", f"{len(up)} upstream, {len(down)} downstream, {len(incomplete)} incomplete mappings.")
    return {"upstream": up, "downstream": down, "incomplete": incomplete, "affinity_group": group_names,
            "critical_dependencies": critical_ext, "mapping_complete": bool(ctx.dependencies) and not incomplete, "notes": notes}


# ---------------- Agent 4: Technical ----------------
def _suit(criteria, must=None, min_met=None):
    met = sum(1 for c in criteria if c["status"] == "met")
    unknown = sum(1 for c in criteria if c["status"] == "unknown")
    score = round(100 * met / len(criteria)) if criteria else 0
    blocked = must and any(c["status"] == "not_met" for c in criteria if c["criterion"] in must)
    must_unknown = must and any(c["status"] == "unknown" for c in criteria if c["criterion"] in must)
    if blocked:
        status = "Not suitable"
    elif must_unknown or (unknown and met < (min_met or len(criteria))):
        status = "Not assessed" if met == 0 else "Partially assessed"
    elif min_met is not None:
        status = "Suitable" if met >= min_met else "Not justified"
    else:
        status = "Suitable" if score >= 60 else "Limited"
    return {"status": status, "score": score, "criteria": criteria}


def technical_agent(ctx, infra, deps):
    rp = runtime_profile(ctx)
    cr = ctx.v("container_readiness")
    containerized = "unknown" if cr is None else ("met" if cr in ("Containerized", "Dockerfile available") else "not_met")
    stateless = "unknown" if ctx.v("stateful") is None else ("met" if ctx.v("stateful") == "Stateless" else "not_met")
    no_fs = {"met": "not_met", "not_met": "met", "unknown": "unknown"}[yn(ctx, "filesystem_dependencies")]
    no_os = {"met": "not_met", "not_met": "met", "unknown": "unknown"}[yn(ctx, "os_level_dependencies")]
    webish = "unknown" if ctx.v("app_type") is None else ("met" if ctx.v("app_type") in ("Web application", "API", "Mixed") else "not_met")
    container = _suit([
        C("Containerized or Dockerfile available", containerized, [ctx.ref("container_readiness")]),
        C("Stateless processing", stateless, [ctx.ref("stateful")]),
        C("No local file-system dependency", no_fs, [ctx.ref("filesystem_dependencies")]),
        C("No OS-level dependencies", no_os, [ctx.ref("os_level_dependencies")]),
        C("Runtime supported on Linux or Windows containers", "unknown" if not rp["known"] else ("not_met" if rp["legacy_runtime"] else "met"),
          [ctx.ref("programming_language"), ctx.ref("runtime_version")], rp["runtime_text"]),
    ], must=["Containerized or Dockerfile available"])
    services = ctx.v("deployable_services")
    try:
        services_ok = "unknown" if services is None else ("met" if float(services) >= ctx.rules["k8s_min_services"] else "not_met")
    except (TypeError, ValueError):
        services_ok = "unknown"
    scaling = ctx.v("scaling_requirements")
    kubernetes = _suit([
        C("Containerized workload", containerized, [ctx.ref("container_readiness")]),
        C(f"Multiple independently deployable services (>= {ctx.rules['k8s_min_services']})", services_ok, [ctx.ref("deployable_services")]),
        C("Orchestration requirement stated", yn(ctx, "orchestration_required"), [ctx.ref("orchestration_required")]),
        C("Scaling / availability needs justify orchestration", "unknown" if scaling is None else ("met" if scaling in ("Highly elastic", "Moderate variability") else "not_met"), [ctx.ref("scaling_requirements")]),
        C("Existing Kubernetes skills and operating model", yn(ctx, "k8s_skills"), [ctx.ref("k8s_skills")]),
    ], must=["Containerized workload"], min_met=ctx.rules["k8s_min_criteria"])
    k8s_specific = ctx.v("kubernetes_readiness") == "Running on Kubernetes" or ctx.v("orchestration_required") == "Yes"
    app_paas = {}
    for p in PROVIDERS:
        supported = "unknown" if not rp["family"] else ("met" if rp["family"] in ctx.rules["paas_runtime_support"][p] else "not_met")
        app_paas[p] = _suit([
            C("Web application or API workload", webish, [ctx.ref("app_type")]),
            C(f"Runtime supported by {ctx.rules['platform_catalog'][p]['app_paas']}", supported, [ctx.ref("programming_language"), ctx.ref("framework")], rp["family"] or "runtime unknown"),
            C("No OS-level dependencies", no_os, [ctx.ref("os_level_dependencies")]),
            C("Stateless or externalisable session", stateless, [ctx.ref("stateful")]),
            C("No local file-system dependency", no_fs, [ctx.ref("filesystem_dependencies")]),
            C("No Kubernetes-specific requirement", "not_met" if k8s_specific else "met", [ctx.ref("kubernetes_readiness"), ctx.ref("orchestration_required")]),
        ], must=["Web application or API workload", f"Runtime supported by {ctx.rules['platform_catalog'][p]['app_paas']}", "No OS-level dependencies"])
    iaas_reasons = [x for x in [
        C("Legacy / end-of-support operating system", "met" if rp["legacy_os"] else ("unknown" if not rp["os_text"] else "not_met"), [ctx.ref("operating_system"), ctx.ref("os_version")]),
        C("Unsupported or legacy runtime", "met" if rp["legacy_runtime"] else ("unknown" if not rp["known"] else "not_met"), [ctx.ref("language_version")]),
        C("OS-level dependencies", yn(ctx, "os_level_dependencies"), [ctx.ref("os_level_dependencies")]),
        C("Vendor installation requirement", "met" if ctx.v("installation_mechanism") == "Vendor installer" else ("unknown" if ctx.v("installation_mechanism") is None else "not_met"), [ctx.ref("installation_mechanism")]),
        C("Source code unavailable (limited modernization)", yn(ctx, "source_code_available", "No"), [ctx.ref("source_code_available")]),
    ]]
    iaas = {"status": "Suitable", "score": 100 if any(c["status"] == "met" for c in iaas_reasons) else 50, "criteria": iaas_reasons,
            "note": "IaaS can host the workload as-is; preferred only when PaaS options are not technically viable or policy requires."}
    dbs = []
    for d in ctx.databases:
        eng = f"{d.get('engine', '')} {d.get('version', '')}".lower()
        fam = next((k for k in ctx.rules["db_targets"] if k in eng or (k == "postgres" and "postgre" in eng)), None)
        eol = any(p in eng for p in ctx.rules["eol_db_patterns"])
        concerns = []
        if eol:
            concerns.append("Engine version is end-of-support; upgrade path must be validated.")
        try:
            if float(d.get("stored_procedures") or 0) > 100:
                concerns.append(f"{d.get('stored_procedures')} stored procedures increase migration complexity.")
        except (TypeError, ValueError):
            pass
        dbs.append({"id": d["id"], "db_name": d.get("db_name"), "engine": f"{d.get('engine', '')} {d.get('version', '')}".strip(),
                    "candidates": ctx.rules["db_targets"].get(fam, {}), "eol": eol, "concerns": concerns,
                    "compatibility_status": "Compatibility assessment required — not assumed compatible",
                    "evidence": [{"kind": "database", "id": d["id"], "label": d.get("db_name"), "source_type": d.get("source_type")}]})
    findings = []

    def F(sev, cat, title, detail, ev):
        findings.append({"severity": sev, "category": cat, "title": title, "detail": detail, "evidence": ev})
    if rp["legacy_os"]:
        F("high", "Runtime compatibility", "End-of-support operating system", f"{rp['os_text']} is beyond mainstream support.", [ctx.ref("operating_system"), ctx.ref("os_version")])
    if rp["legacy_runtime"]:
        F("high", "Runtime compatibility", "Legacy runtime", f"{rp['runtime_text']} is not supported on managed platforms.", [ctx.ref("language_version")])
    if rp["family"] == "dotnetfw":
        F("medium", "Runtime compatibility", ".NET Framework requires Windows hosting", "Linux containers and Linux PaaS plans are not viable without porting to modern .NET; Windows App Service / Windows containers or VMs remain options.", [ctx.ref("framework"), ctx.ref("programming_language")])
    if not rp["known"]:
        F("high", "Data gap", "Runtime not documented", "Programming language/runtime details are missing; compatibility cannot be assessed.", [ctx.ref("programming_language")])
    for key, title in [("encryption_at_rest", "Encryption at rest not in place"), ("encryption_in_transit", "Encryption in transit not in place")]:
        if ctx.v(key) == "No":
            F("high", "Security gap", title, "Required control is not implemented according to the questionnaire.", [ctx.ref(key)])
    if any(w in ctx.s("secrets_management") for w in ["config", "plain", "hardcoded", "none", "web.config"]):
        F("high", "Security gap", "Secrets stored in configuration", "Secrets should move to a managed vault before migration.", [ctx.ref("secrets_management")])
    for key, title in [("sast", "No SAST"), ("dependency_scanning", "No dependency scanning")]:
        if ctx.v(key) == "No":
            F("medium", "Security gap", title, "Secure development control missing.", [ctx.ref(key)])
    if ctx.v("monitoring_solution") is None:
        F("medium", "Operational gap", "Monitoring solution not documented", "Monitoring and alerting approach must be confirmed.", [ctx.ref("monitoring_solution")])
    if ctx.v("vendor_support_status") == "Unsupported":
        F("high", "Constraint", "Vendor support ended", "Vendor no longer supports the product; migration options are constrained.", [ctx.ref("vendor_support_status")])
    if ctx.v("licensing_constraints"):
        F("medium", "Constraint", "Licensing constraints", str(ctx.v("licensing_constraints")), [ctx.ref("licensing_constraints")])
    for d in dbs:
        for c in d["concerns"]:
            F("medium", "Database", f"{d['db_name']}: {c.split(';')[0]}", c, d["evidence"])
    for c in infra["concerns"]:
        F(c["severity"], "Infrastructure", c["title"], c["detail"], c["evidence"])
    if deps["incomplete"]:
        F("medium", "Dependencies", f"{len(deps['incomplete'])} dependency mappings incomplete", "Protocol, port or confirmation missing.", [])
    high = sum(1 for f in findings if f["severity"] == "high")
    complexity = "Undetermined" if not rp["known"] else ("High" if high >= 3 else "Medium" if high >= 1 or len(findings) >= 4 else "Low")
    ctx.note("technical", f"Container: {container['status']}; Kubernetes: {kubernetes['status']}; {len(findings)} findings.")
    return {"runtime_profile": rp, "container_suitability": container, "kubernetes_suitability": kubernetes,
            "app_paas_suitability": app_paas, "iaas_suitability": iaas, "database_compatibility": dbs,
            "findings": findings, "modernization_complexity": complexity}


# ---------------- Agent 5: Disposition ----------------
def disposition_agent(ctx, disc, tech, deps):
    rp = tech["runtime_profile"]
    src = yn(ctx, "source_code_available")
    paas_ok = any(v["status"] == "Suitable" for v in tech["app_paas_suitability"].values()) or tech["container_suitability"]["status"] == "Suitable"
    constraint_txt = ctx.s("migration_constraints")
    contractual = bool(re.search(r"contract|cannot (be )?migrat|must remain|legal hold|licen[cs]e prohibits", constraint_txt))
    lifecycle = ctx.v("app_lifecycle")
    matrix = {
        "Retire": [
            C("Business capability no longer required", yn(ctx, "capability_still_required", "No"), [ctx.ref("capability_still_required")]),
            C("Replacement application exists", yn(ctx, "replacement_available"), [ctx.ref("replacement_available")]),
            C("Lifecycle marked obsolete", "unknown" if lifecycle is None else ("met" if lifecycle == "Obsolete" else "not_met"), [ctx.ref("app_lifecycle")]),
        ],
        "Retain": [
            C("Dependency or contractual restriction on migration", "met" if contractual else ("unknown" if not constraint_txt else "not_met"), [ctx.ref("migration_constraints")]),
            C("Application still required", yn(ctx, "capability_still_required"), [ctx.ref("capability_still_required")]),
            C("Lifecycle sunset (retirement not imminent)", "unknown" if lifecycle is None else ("met" if lifecycle == "Sunset" else "not_met"), [ctx.ref("app_lifecycle")]),
        ],
        "Rehost": [
            C("Legacy compatibility constraint (OS/runtime)", "met" if (rp["legacy_os"] or rp["legacy_runtime"]) else ("unknown" if not rp["known"] else "not_met"), [ctx.ref("operating_system"), ctx.ref("os_version"), ctx.ref("language_version")]),
            C("Vendor installation or OS-level dependency", "met" if (ctx.v("installation_mechanism") == "Vendor installer" or ctx.v("os_level_dependencies") == "Yes") else ("unknown" if ctx.v("installation_mechanism") is None and ctx.v("os_level_dependencies") is None else "not_met"), [ctx.ref("installation_mechanism"), ctx.ref("os_level_dependencies")]),
            C("Limited modernization opportunity (no source code)", yn(ctx, "source_code_available", "No"), [ctx.ref("source_code_available")]),
            C("IaaS can support existing requirements", "met" if ctx.infra else "unknown", [{"kind": "infrastructure", "label": f"{len(ctx.infra)} servers"}]),
        ],
        "Replatform": [
            C("Supported managed platform available", "met" if paas_ok else ("unknown" if not rp["known"] else "not_met"), []),
            C("Runtime can move with limited modification", "not_met" if rp["legacy_runtime"] else ("unknown" if not rp["known"] else "met"), [ctx.ref("language_version")]),
            C("Managed database candidate exists (compatibility to be validated)", "met" if any(d["candidates"] for d in tech["database_compatibility"]) else ("unknown" if not ctx.databases else "not_met"), []),
            C("Source code or configuration access", src, [ctx.ref("source_code_available")]),
        ],
        "Refactor": [
            C("Source code available", src, [ctx.ref("source_code_available")]),
            C("Modern supported runtime", "met" if rp["modern_runtime"] else ("unknown" if not rp["known"] else "not_met"), [ctx.ref("language_version")]),
            C("Container-ready", tech["container_suitability"]["criteria"][0]["status"], [ctx.ref("container_readiness")]),
            C("Benefits from cloud-native services (elastic scaling / services)", "met" if ctx.v("scaling_requirements") == "Highly elastic" or ctx.v("architecture_style") == "Microservices" else ("unknown" if ctx.v("scaling_requirements") is None else "not_met"), [ctx.ref("scaling_requirements"), ctx.ref("architecture_style")]),
        ],
        "Rearchitect": [
            C("Monolithic architecture requiring restructuring", "unknown" if ctx.v("architecture_style") is None else ("met" if ctx.v("architecture_style") == "Monolithic" else "not_met"), [ctx.ref("architecture_style")]),
            C("Scalability/resiliency requirements justify redesign", "met" if ctx.v("scaling_requirements") == "Highly elastic" else ("unknown" if ctx.v("scaling_requirements") is None else "not_met"), [ctx.ref("scaling_requirements")]),
            C("Source code available", src, [ctx.ref("source_code_available")]),
            C("Business criticality supports investment", "unknown" if ctx.v("business_criticality") is None else ("met" if ctx.v("business_criticality") in ("Critical", "High") else "not_met"), [ctx.ref("business_criticality")]),
        ],
    }
    scores = {}
    for r, crit in matrix.items():
        met = sum(1 for c in crit if c["status"] == "met")
        scores[r] = round(met / len(crit), 2)
    if src == "not_met":
        scores["Refactor"] = scores["Rearchitect"] = 0.0
    if ctx.v("app_lifecycle") == "Obsolete" or ctx.v("capability_still_required") == "No":
        pass
    elif scores["Retire"] < 1:
        scores["Retire"] = round(scores["Retire"] * 0.5, 2)
    if not contractual:
        scores["Retain"] = 0.0
    if rp["legacy_runtime"] or not paas_ok:
        scores["Replatform"] = min(scores["Replatform"], 0.5)
    ranked = sorted(scores.items(), key=lambda kv: (-kv[1], ["Retire", "Retain", "Rehost", "Replatform", "Refactor", "Rearchitect"].index(kv[0])))
    if scores["Retire"] >= 0.66:
        ranked = [("Retire", scores["Retire"])] + [x for x in ranked if x[0] != "Retire"]
    mandatory_missing = disc["missing_mandatory"]
    mandatory_conflicts = [c for c in disc["conflicts"] if any(c["field"] in v for v in ctx.rules["mandatory_fields"].values())]
    top, top_score = ranked[0]
    needs_info = bool(mandatory_missing) or bool(mandatory_conflicts) or top_score < ctx.rules["disposition_min_score"]
    primary = "NEEDS_INFORMATION" if needs_info else top
    alternative = top if needs_info and top_score > 0 else ranked[1][0] if ranked[1][1] > 0 else None
    blockers = [f"Missing mandatory: {m['label']}" for m in mandatory_missing] + [f"Unresolved conflict: {c['label']}" for c in mandatory_conflicts]
    if needs_info and not blockers:
        blockers.append("Evidence is insufficient to support any disposition above the configured threshold.")
    blockers += [f["title"] for f in tech["findings"] if f["severity"] == "high"]
    dep_cons = deps["notes"] + ([f"Critical dependency: {d['name']} ({d['cloud'] or 'location unknown'})" for d in deps["critical_dependencies"]])
    effort = "Undetermined — insufficient information" if needs_info else {
        "Retire": "Low (decommissioning; subject to data archival needs)", "Retain": "Minimal (no migration in scope)",
        "Rehost": "Low to Medium category", "Replatform": "Medium category", "Refactor": "Medium to High category",
        "Rearchitect": "High category"}[primary]
    db_cons = [f"{d['db_name']} ({d['engine']}): {d['compatibility_status']}" for d in tech["database_compatibility"]] or ["No database records captured — database considerations not assessed."]
    sec_cons = [f["title"] for f in tech["findings"] if f["category"] == "Security gap"] or ["No security gaps derived from answers; specialist validation still required."]
    net_cons = [f"{n.get('source_system')} → {n.get('destination_system')} {n.get('protocol') or ''}/{n.get('port') or ''}" for n in ctx.network] or ["No network flows captured — network assessment incomplete."]
    decisions = []
    if primary == "Retire":
        decisions.append("Business sponsor confirmation of retirement and data archival approach.")
    if deps["affinity_group"]:
        decisions.append("Confirm migration wave grouping with affinity group members.")
    reason = (f"Insufficient mandatory evidence to recommend a disposition. Indicative leaning: {top} (score {top_score})." if needs_info
              else f"{top} scored highest ({top_score}) on the disposition matrix; " + "; ".join(c["criterion"] for c in matrix[top] if c["status"] == "met") + ".")
    ctx.note("disposition", f"Primary {primary}; alternative {alternative}; scores {scores}.")
    return {"primary": primary, "alternative": alternative, "scores": scores, "matrix": matrix, "reasoning": reason,
            "technical_justification": "; ".join(f["title"] for f in tech["findings"][:5]) or "No technical findings recorded.",
            "business_justification": f"Criticality: {ctx.v('business_criticality') or 'unknown'}; lifecycle: {lifecycle or 'unknown'}; capability required: {ctx.v('capability_still_required') or 'unknown'}.",
            "complexity": tech["modernization_complexity"], "effort_category": effort, "blockers": blockers,
            "business_considerations": [x for x in [ctx.v("retirement_plans"), ctx.v("migration_constraints"), ctx.v("regulatory_requirements")] if x],
            "security_considerations": sec_cons, "database_considerations": db_cons, "network_considerations": net_cons,
            "dependency_considerations": dep_cons or ["No dependency considerations recorded."],
            "prerequisites": (["Resolve missing mandatory information"] if needs_info else []) + ["Database compatibility assessment"] * bool(ctx.databases) + ["Confirm dependency mappings"] * bool(deps["incomplete"]),
            "assumptions": ["Inferred and unvalidated values are treated as provisional.", "No cost or timeline estimate is produced without supplied cost data."],
            "required_decisions": decisions, "open_questions": [m["label"] for m in mandatory_missing] + [f"Confirm dependency: {d['name']}" for d in deps["incomplete"]],
            "missing_information": mandatory_missing}


# ---------------- Agent 6 + platform: Cloud strategy ----------------
def platform_agent(ctx, tech, provider, eligible_cats=None):
    cat_status = {"kubernetes": tech["kubernetes_suitability"], "app_paas": tech["app_paas_suitability"][provider],
                  "container_paas": tech["container_suitability"], "iaas": tech["iaas_suitability"]}
    catalog = ctx.rules["platform_catalog"][provider]
    prohibited = {s.lower() for s in ctx.policy["prohibited_services"]}
    approved = {s.lower() for s in ctx.policy["approved_services"]}
    evaluated, selected, alternative = [], None, None
    for rank, cat in enumerate(ctx.policy["platform_preference"], 1):
        svc = catalog[cat]
        st = cat_status[cat]
        reason = None
        if svc.lower() in prohibited:
            reason = "Prohibited by customer policy (hard restriction)."
        elif approved and svc.lower() not in approved:
            reason = "Not in the approved services list."
        elif st["status"] != "Suitable":
            reason = f"Technical suitability: {st['status']}."
        item = {"rank": rank, "category": cat, "category_label": CATEGORIES[cat], "service": svc, "status": st["status"],
                "score": st["score"], "eligible": reason is None, "reason": reason or "Eligible and technically suitable.",
                "criteria": st["criteria"]}
        evaluated.append(item)
        if reason is None and selected is None:
            selected = item
        elif reason is None and alternative is None:
            alternative = item
    return {"provider": provider, "selected": selected, "alternative": alternative, "evaluated": evaluated}


def _matches_rule(app, answers, rule):
    field, value = rule.get("field"), str(rule.get("value", "")).lower()
    actual = app.get(field) if field in app else (answers.get(field) or {}).get("value")
    if isinstance(actual, list):
        return value in [str(x).lower() for x in actual]
    return str(actual or "").lower() == value and value != ""


def cloud_agent(ctx, tech, deps):
    pol, w = ctx.policy, ctx.policy["weights"]
    group_hit = next((r for r in pol["group_rules"] if _matches_rule(ctx.app, ctx.answers, r)), None)
    dep_items = deps["upstream"] + deps["downstream"]
    total_w = sum((3 if d["criticality"] == "High" else 2 if d["criticality"] == "Medium" else 1) * (1.5 if d["latency_sensitive"] == "Yes" else 1) for d in dep_items) or 0
    results = {}
    for p in PROVIDERS:
        label = PROVIDER_LABEL[p]
        hard = []
        if p in pol["prohibited_providers"]:
            hard.append("Provider prohibited by customer policy.")
        if pol["cloud_mode"] == "single_cloud_mandatory" and pol.get("mandated_provider") and pol["mandated_provider"] != p:
            hard.append(f"Single-cloud policy mandates {PROVIDER_LABEL.get(pol['mandated_provider'], pol['mandated_provider'])}.")
        if group_hit and group_hit.get("hard") and group_hit.get("provider") != p:
            hard.append(f"Application group rule ({group_hit['field']} = {group_hit['value']}) mandates {PROVIDER_LABEL.get(group_hit['provider'])}.")
        if pol["mandatory_landing_zone"] and not pol["landing_zones"].get(p):
            hard.append("Mandatory landing zone is not available for this provider.")
        if pol["data_residency"] and not pol["approved_regions"].get(p):
            hard.append(f"No approved region satisfies data residency '{pol['data_residency']}'.")
        aff_ev, aff_w = [], 0.0
        for d in dep_items:
            dc = (d["cloud"] or "").lower()
            if dc == p or dc == label.lower():
                wt = (3 if d["criticality"] == "High" else 2 if d["criticality"] == "Medium" else 1) * (1.5 if d["latency_sensitive"] == "Yes" else 1)
                wt *= 1 if d["classification"] == "Confirmed" else 0.5
                aff_w += wt
                aff_ev.append({"kind": "dependency", "id": d["id"], "label": f"{d['name']} ({d['classification']}, {d['criticality'] or 'criticality unknown'})"})
        for db_ in ctx.databases:
            if (db_.get("hosting_location") or "").lower() == label.lower():
                aff_w += 2
                total_w += 0
                aff_ev.append({"kind": "database", "id": db_["id"], "label": f"Database {db_.get('db_name')} already in {label}"})
        affinity = min(100, round(100 * aff_w / total_w)) if total_w else 0
        if pol["landing_zones"].get(p):
            affinity = min(100, affinity + 10)
            aff_ev.append({"kind": "policy", "label": f"{label} landing zone available"})
        if pol["existing_investments"].get(p):
            affinity = min(100, affinity + 10)
            aff_ev.append({"kind": "policy", "label": f"Existing investment: {pol['existing_investments'][p]}"})
        if not pol["affinity_enabled"]:
            affinity = 0
        plat = platform_agent(ctx, tech, p)
        tech_items = []
        fam = tech["runtime_profile"]["family"]
        rt_ok = fam and fam in ctx.rules["paas_runtime_support"][p]
        tech_items.append(("Managed runtime support", 100 if rt_ok else 40 if fam else 0))
        db_ok = [bool(d["candidates"].get(p)) for d in tech["database_compatibility"]]
        tech_items.append(("Managed database candidates", 100 if db_ok and all(db_ok) else 40 if db_ok else 50))
        technical = round(sum(s for _, s in tech_items) / len(tech_items))
        platform_score = plat["selected"]["score"] if plat["selected"] else 0
        prio = pol["provider_priority"]
        business = {0: 100, 1: 60, 2: 30}.get(prio.index(p) if p in prio else 9, 0)
        if group_hit and group_hit.get("provider") == p:
            business = 100
        wsum = sum(w.values()) or 1
        overall = round((w["technical"] * technical + w["affinity"] * affinity + w["platform"] * platform_score + w["business"] * business) / wsum)
        results[p] = {
            "provider": p, "label": label, "eligible": not hard, "hard_policy": hard, "overall_score": overall if not hard else 0,
            "factors": [
                {"factor": "Hard policy eligibility", "score": None, "weight": None, "result": "Eligible" if not hard else "Ineligible", "detail": hard or ["All hard restrictions satisfied."], "evidence": [{"kind": "policy", "label": "Program cloud policy"}]},
                {"factor": "Technical suitability", "score": technical, "weight": w["technical"], "detail": [f"{n}: {s}" for n, s in tech_items], "evidence": [ctx.ref("programming_language")]},
                {"factor": "Cloud affinity", "score": affinity, "weight": w["affinity"], "detail": [e["label"] for e in aff_ev] or ["No dependencies or assets in this provider recorded."], "evidence": aff_ev},
                {"factor": "Platform suitability", "score": platform_score, "weight": w["platform"], "detail": [f"Selected: {plat['selected']['service']}" if plat["selected"] else "No eligible platform"], "evidence": []},
                {"factor": "Business preference", "score": business, "weight": w["business"], "detail": [f"Priority position {prio.index(p) + 1 if p in prio else 'n/a'}" + (" (application group rule)" if group_hit and group_hit.get("provider") == p else "")], "evidence": [{"kind": "policy", "label": "Provider priority"}]},
            ],
            "platform": plat,
        }
    eligible = sorted([r for r in results.values() if r["eligible"]], key=lambda r: (-r["overall_score"], pol["provider_priority"].index(r["provider"]) if r["provider"] in pol["provider_priority"] else 9))
    preferred = eligible[0]["provider"] if eligible else None
    alternative = eligible[1]["provider"] if len(eligible) > 1 else None
    default_first = pol["provider_priority"][0] if pol["provider_priority"] else None
    rationale = []
    if preferred:
        r = results[preferred]
        rationale.append(f"{r['label']} has the highest weighted score ({r['overall_score']}) among eligible providers.")
        aff = r["factors"][2]
        if preferred != default_first and aff["score"] > results.get(default_first, {}).get("factors", [{}, {}, {"score": 0}])[2]["score"]:
            rationale.append(f"Dependency affinity ({aff['score']}) outweighs the default {PROVIDER_LABEL.get(default_first)} preference.")
    else:
        rationale.append("No provider satisfies the hard policy restrictions; recommendation withheld.")
    validations = ["Data residency and approved regions", "Security controls and mandatory security services", "Landing zone readiness",
                   "Hybrid connectivity and latency for dependencies", "Target service compatibility",
                   "Cost — " + ("cost information supplied; validate with pricing team" if pol["cost_information"] else "no cost information supplied; not evaluated"),
                   "Customer policy conformance"]
    ctx.note("cloud", f"Preferred {preferred}, alternative {alternative}; scores " + ", ".join(f"{k}:{v['overall_score']}" for k, v in results.items()))
    return {"preferred": preferred, "alternative": alternative, "providers": results, "rationale": rationale,
            "validations_required": validations, "group_rule_applied": group_hit,
            "constraints": [f"Affinity group: {', '.join(deps['affinity_group'])}"] if deps["affinity_group"] else []}


# ---------------- Agent 7: Governance ----------------
def governance_agent(ctx, tech, provider):
    if not provider:
        return {"provider": None, "frameworks": None, "pillars": [], "note": "No eligible provider; framework assessment not performed."}

    def st(keys_good, keys_bad=()):
        vals = [ctx.v(k) for k in keys_good]
        if all(v is None for v in vals):
            return "Not assessed"
        if any(ctx.v(k) == "No" for k in keys_good) or any(ctx.v(k) for k in keys_bad):
            return "Gap identified"
        if any(v is None for v in vals):
            return "Partially assessed"
        return "Meets stated requirement"
    fw = FRAMEWORKS[provider]
    sec_gaps = [f["title"] for f in tech["findings"] if f["category"] == "Security gap"]
    pillars = [
        {"pillar": "Security", "status": "Gap identified" if sec_gaps else st(["encryption_at_rest", "encryption_in_transit", "secrets_management", "identity_provider"]),
         "gaps": sec_gaps, "evidence": [ctx.ref(k) for k in ["encryption_at_rest", "encryption_in_transit", "secrets_management"]],
         "recommendation": "Adopt managed identity, vault-based secrets and platform encryption defaults."},
        {"pillar": "Reliability", "status": st(["availability_target", "rto", "rpo", "dr_requirements"]),
         "gaps": [] if ctx.v("dr_requirements") else ["DR requirements not documented"], "evidence": [ctx.ref(k) for k in ["availability_target", "rto", "rpo"]],
         "recommendation": "Map RTO/RPO to zone/region redundancy options of the target platform."},
        {"pillar": "Cost optimization", "status": "Not assessed" if not ctx.policy["cost_information"] else "Partially assessed",
         "gaps": ["No cost information supplied"] if not ctx.policy["cost_information"] else [], "evidence": [],
         "recommendation": "Collect utilisation and licensing data for right-sizing."},
        {"pillar": "Performance efficiency", "status": st(["concurrent_users", "scaling_requirements"]), "gaps": [],
         "evidence": [ctx.ref("concurrent_users"), ctx.ref("scaling_requirements")], "recommendation": "Validate latency for critical dependencies after placement."},
        {"pillar": "Operational excellence", "status": st(["monitoring_solution", "logging_solution", "patch_mgmt", "change_mgmt"]),
         "gaps": [f["title"] for f in tech["findings"] if f["category"] == "Operational gap"], "evidence": [ctx.ref("monitoring_solution"), ctx.ref("logging_solution")],
         "recommendation": "Integrate with target-native monitoring and IaC-based change control."},
        {"pillar": "Governance", "status": "Requires specialist validation" if (ctx.v("regulatory_requirements") or ctx.v("compliance_requirements") or ctx.policy["mandatory_security_services"]) else st(["data_classification"]),
         "gaps": (["Landing zone not available"] if not ctx.policy["landing_zones"].get(provider) else []),
         "evidence": [ctx.ref("regulatory_requirements"), ctx.ref("compliance_requirements"), ctx.ref("data_classification")],
         "recommendation": "Confirm regulatory obligations with the compliance office; questionnaire answers alone do not establish compliance."},
        {"pillar": "Sustainability", "status": "Not assessed", "gaps": [], "evidence": [], "recommendation": "Assess after utilisation data is available."},
    ]
    for p in pillars:
        p["framework_reference"] = f"{fw['wellarchitected']} — {p['pillar']}"
    ctx.note("governance", f"{fw['wellarchitected']}: " + ", ".join(f"{p['pillar']}={p['status']}" for p in pillars))
    return {"provider": provider, "frameworks": fw, "pillars": pillars,
            "disclaimer": "This is not a compliance certification. Results reflect stated requirements only and require specialist validation."}


def confidence(ctx, keys):
    vals = [ctx.answers.get(k) for k in keys if ctx.v(k) is not None]
    if not vals:
        return {"level": "Low", "ratio": 0.0}
    strong = sum(1 for a in vals if a.get("validation_status") == "validated" or a.get("source_type") in ("user_provided", "architect_validated"))
    ratio = round(strong / len(vals), 2)
    coverage = len(vals) / len(keys)
    level = "High" if ratio >= 0.75 else "Medium" if ratio >= 0.4 else "Low"
    if coverage < 0.5:
        level = "Low"
    elif coverage < 0.8 and level == "High":
        level = "Medium"
    return {"level": level, "ratio": ratio,
            "basis": f"{strong} of {len(vals)} available decision inputs are user-provided or validated; {len(vals)} of {len(keys)} decision inputs present"}


def run_assessment(context: dict) -> dict:
    ctx = Ctx(context)
    disc = discovery_agent(ctx)
    infra = infrastructure_agent(ctx)
    deps = dependency_agent(ctx)
    tech = technical_agent(ctx, infra, deps)
    disp = disposition_agent(ctx, disc, tech, deps)
    cloud = cloud_agent(ctx, tech, deps)
    if disp["primary"] in ("Retire", "Retain"):
        cloud["note"] = f"Disposition is {disp['primary']}; cloud and platform targets are informational only."
    if disp["primary"] == "NEEDS_INFORMATION":
        cloud["indicative_only"] = True
        cloud["note"] = "Mandatory information is missing; cloud and platform results are indicative only and are not a recommendation."
    pref = cloud["preferred"]
    platform = cloud["providers"][pref]["platform"] if pref else None
    gov = governance_agent(ctx, tech, pref)
    decision_keys = [k for ks in ctx.rules["mandatory_fields"].values() for k in ks]
    return {"engine": ENGINE_VERSION, "completeness_pct": disc["completeness_pct"], "confidence": confidence(ctx, decision_keys),
            "agents": {"discovery": disc, "infrastructure": infra, "dependency": deps, "technical": tech,
                       "disposition": disp, "cloud": cloud, "platform": platform, "governance": gov},
            "log": ctx.log}
