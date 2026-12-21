import io
import json
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from app.assessment.config import DISPOSITIONS
from app.assessment.store import db, now, new_id, strip, audit
from app.assessment.auth import current_user, require, program_scope, check_program, load_app
from app.assessment.engine import DEFAULT_POLICY, PROVIDERS, CATEGORIES, Ctx, discovery_agent
from app.assessment.services import program_policy, build_context, execute_assessment, answers_map, labels_and_questions, app_records
from app.assessment.reports import build_report, report_pdf, report_xlsx

router = APIRouter(prefix="/assessment", tags=["assessment"])


# ---------------- Cloud policy ----------------
class Weights(BaseModel):
    technical: int = Field(ge=0, le=100)
    affinity: int = Field(ge=0, le=100)
    platform: int = Field(ge=0, le=100)
    business: int = Field(ge=0, le=100)


class GroupRule(BaseModel):
    field: str
    value: str
    provider: str
    hard: bool = False


class PolicyIn(BaseModel):
    provider_priority: List[str]
    cloud_mode: str
    mandated_provider: Optional[str] = None
    prohibited_providers: List[str] = []
    group_rules: List[GroupRule] = []
    affinity_enabled: bool = True
    platform_preference: List[str]
    approved_services: List[str] = []
    prohibited_services: List[str] = []
    approved_regions: dict
    data_residency: str = ""
    landing_zones: dict
    mandatory_landing_zone: bool = False
    required_encryption: str = ""
    network_restrictions: str = ""
    mandatory_security_services: List[str] = []
    required_backup_policy: str = ""
    mandatory_identity_controls: str = ""
    existing_investments: dict = {}
    cost_information: str = ""
    weights: Weights


@router.get("/programs/{program_id}/policy")
async def get_policy(program_id: str, user=Depends(current_user)):
    check_program(user, program_id)
    doc = await db.customer_cloud_policies.find_one({"program_id": program_id}, {"_id": 0}) or {}
    return {"program_id": program_id, "policy": await program_policy(program_id), "version": doc.get("version", 0),
            "updated_at": doc.get("updated_at"), "updated_by": doc.get("updated_by"), "defaults": DEFAULT_POLICY}


@router.put("/programs/{program_id}/policy")
async def put_policy(program_id: str, body: PolicyIn, user=Depends(require("policy.manage"))):
    check_program(user, program_id)
    p = body.model_dump()
    if sorted(p["provider_priority"]) != sorted(PROVIDERS):
        raise HTTPException(400, "Provider priority must rank azure, aws and gcp")
    if sorted(p["platform_preference"]) != sorted(CATEGORIES):
        raise HTTPException(400, "Platform preference must rank all platform categories")
    if p["cloud_mode"] not in ("multi_cloud_allowed", "single_cloud_mandatory"):
        raise HTTPException(400, "Invalid cloud mode")
    if p["cloud_mode"] == "single_cloud_mandatory" and p["mandated_provider"] not in PROVIDERS:
        raise HTTPException(400, "Single-cloud mode requires a mandated provider")
    if sum(p["weights"].values()) == 0:
        raise HTTPException(400, "At least one weight must be greater than zero")
    if any(r["provider"] not in PROVIDERS for r in p["group_rules"]):
        raise HTTPException(400, "Group rule provider must be azure, aws or gcp")
    prev = await db.customer_cloud_policies.find_one({"program_id": program_id}, {"_id": 0})
    version = (prev or {}).get("version", 0) + 1
    if prev:
        await db.customer_cloud_policy_history.insert_one({**prev, "archived_at": now()})
    await db.customer_cloud_policies.update_one({"program_id": program_id}, {"$set": {
        "program_id": program_id, "policy": p, "version": version, "updated_at": now(), "updated_by": user["email"]}}, upsert=True)
    await audit(user, "policy.update", "cloud_policy", program_id, program_id, {"version": version})
    return await get_policy(program_id, user)


# ---------------- Readiness & runs ----------------
@router.get("/applications/{app_id}/readiness")
async def readiness(app_id: str, user=Depends(current_user)):
    app = await load_app(app_id, user)
    ctx = await build_context(app)
    return discovery_agent(Ctx(ctx))


@router.post("/applications/{app_id}/assessments")
async def run(app_id: str, user=Depends(require("assessment.run"))):
    app = await load_app(app_id, user)
    if app["status"] == "Assessment In Progress":
        raise HTTPException(409, "An assessment is already in progress")
    return await execute_assessment(app, user)


SUMMARY_PROJ = {"_id": 0, "id": 1, "app_id": 1, "program_id": 1, "version": 1, "status": 1, "created_at": 1, "created_by": 1,
                "completeness_pct": 1, "confidence": 1, "human_decision": 1, "agents.disposition.primary": 1,
                "agents.disposition.alternative": 1, "agents.cloud.preferred": 1, "agents.cloud.alternative": 1,
                "agents.platform.selected.service": 1, "engine": 1, "reviewed_by": 1}


@router.get("/applications/{app_id}/assessments")
async def list_runs(app_id: str, user=Depends(current_user)):
    await load_app(app_id, user)
    return await db.assessment_runs.find({"app_id": app_id}, SUMMARY_PROJ).sort("version", -1).to_list(100)


@router.get("/assessments")
async def list_all_runs(program_id: Optional[str] = None, include_superseded: bool = False, user=Depends(current_user)):
    q = program_scope(user)
    if program_id:
        check_program(user, program_id)
        q["program_id"] = program_id
    if not include_superseded:
        q["status"] = {"$ne": "Superseded"}
    runs = await db.assessment_runs.find(q, SUMMARY_PROJ).sort("created_at", -1).to_list(2000)
    names = {a["id"]: a for a in await db.applications.find(program_scope(user), {"_id": 0, "id": 1, "name": 1, "app_code": 1, "synthetic": 1}).to_list(5000)}
    for r in runs:
        r["app_name"] = names.get(r["app_id"], {}).get("name")
        r["app_code"] = names.get(r["app_id"], {}).get("app_code")
        r["synthetic"] = names.get(r["app_id"], {}).get("synthetic")
    return runs


async def _run(run_id, user):
    r = await db.assessment_runs.find_one({"id": run_id, **program_scope(user)}, {"_id": 0})
    if not r:
        raise HTTPException(404, "Assessment not found")
    return r


@router.get("/assessments/{run_id}")
async def get_run(run_id: str, user=Depends(current_user)):
    r = await _run(run_id, user)
    r["application"] = await load_app(r["app_id"], user)
    return r


class OverrideIn(BaseModel):
    disposition: str
    cloud: Optional[str] = None
    platform: Optional[str] = None
    justification: str = Field(min_length=20)


@router.post("/assessments/{run_id}/override")
async def override(run_id: str, body: OverrideIn, user=Depends(require("assessment.override"))):
    r = await _run(run_id, user)
    if r["status"] == "Superseded":
        raise HTTPException(400, "Cannot override a superseded assessment")
    if body.disposition not in DISPOSITIONS or (body.cloud and body.cloud not in PROVIDERS):
        raise HTTPException(400, "Invalid disposition or cloud")
    pol = r["policy_snapshot"]
    if body.cloud and (body.cloud in pol.get("prohibited_providers", []) or (pol.get("cloud_mode") == "single_cloud_mandatory" and pol.get("mandated_provider") != body.cloud)):
        raise HTTPException(400, "Selected cloud violates a hard customer policy restriction")
    if body.platform and body.platform.lower() in {s.lower() for s in pol.get("prohibited_services", [])}:
        raise HTTPException(400, "Selected platform is prohibited by customer policy")
    decision = {**body.model_dump(), "by": user["id"], "by_email": user["email"], "at": now(),
                "ai_disposition": r["agents"]["disposition"]["primary"], "ai_cloud": r["agents"]["cloud"]["preferred"]}
    await db.assessment_runs.update_one({"id": run_id}, {"$set": {"human_decision": decision}, "$push": {"override_history": decision}})
    await db.disposition_recommendations.insert_one({"id": new_id("dr_"), "run_id": run_id, "app_id": r["app_id"], "program_id": r["program_id"],
                                                     "primary": body.disposition, "origin": "human", "by": user["email"], "justification": body.justification, "at": now()})
    await db.applications.update_one({"id": r["app_id"]}, {"$set": {"human_disposition": body.disposition}})
    await audit(user, "assessment.override", "assessment_run", run_id, r["program_id"], {"app_id": r["app_id"], **body.model_dump()})
    return await get_run(run_id, user)


class ReviewIn(BaseModel):
    notes: str = Field(min_length=5)


@router.post("/assessments/{run_id}/review")
async def review(run_id: str, body: ReviewIn, user=Depends(require("assessment.review"))):
    r = await _run(run_id, user)
    if r["status"] == "Superseded":
        raise HTTPException(400, "Cannot review a superseded assessment")
    if r["agents"]["disposition"]["primary"] == "NEEDS_INFORMATION" and not r.get("human_decision"):
        raise HTTPException(400, "Assessment returned NEEDS_INFORMATION; collect information and re-run, or record an override with justification")
    await db.assessment_runs.update_one({"id": run_id}, {"$set": {"status": "Reviewed", "reviewed_by": user["email"], "reviewed_at": now(), "review_notes": body.notes}})
    await db.applications.update_one({"id": r["app_id"]}, {"$set": {"status": "Reviewed"}})
    await audit(user, "assessment.review", "assessment_run", run_id, r["program_id"], {"app_id": r["app_id"]})
    return await get_run(run_id, user)


class CommentIn(BaseModel):
    text: str = Field(min_length=2, max_length=4000)
    section: str = "general"
    kind: str = "comment"


@router.get("/assessments/{run_id}/comments")
async def list_comments(run_id: str, user=Depends(current_user)):
    await _run(run_id, user)
    return await db.review_comments.find({"run_id": run_id}, {"_id": 0}).sort("at", 1).to_list(500)


@router.post("/assessments/{run_id}/comments")
async def add_comment(run_id: str, body: CommentIn, user=Depends(require("comment.add"))):
    r = await _run(run_id, user)
    doc = {"id": new_id("cmt_"), "run_id": run_id, "app_id": r["app_id"], "program_id": r["program_id"], **body.model_dump(),
           "by": user["email"], "role": user["role"], "at": now()}
    await db.review_comments.insert_one(dict(doc))
    await audit(user, "comment.add", "review_comment", doc["id"], r["program_id"], {"app_id": r["app_id"], "run_id": run_id})
    return strip(doc)


# ---------------- Reports ----------------
async def _report(run_id, user):
    r = await _run(run_id, user)
    app = await load_app(r["app_id"], user)
    program = await db.migration_programs.find_one({"id": app["program_id"]}, {"_id": 0})
    _, labels, _ = await labels_and_questions()
    return r, build_report(r, app, program, await answers_map(app["id"]), labels, await app_records(app["id"]))


@router.get("/assessments/{run_id}/report")
async def report(run_id: str, user=Depends(current_user)):
    return (await _report(run_id, user))[1]


@router.get("/assessments/{run_id}/export/{fmt}")
async def export(run_id: str, fmt: str, user=Depends(require("report.export"))):
    r, rep = await _report(run_id, user)
    base = f"AMIP_{rep['app_code']}_v{r['version']}"
    if fmt == "pdf":
        data, mt = report_pdf(rep), "application/pdf"
    elif fmt == "xlsx":
        data, mt = report_xlsx(rep), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    elif fmt == "json":
        data, mt = json.dumps({"report": rep, "assessment": r}, indent=2, default=str).encode(), "application/json"
    else:
        raise HTTPException(404, "Unknown format")
    await audit(user, "report.export", "assessment_run", run_id, r["program_id"], {"format": fmt, "app_id": r["app_id"]})
    return StreamingResponse(io.BytesIO(data), media_type=mt, headers={"Content-Disposition": f'attachment; filename="{base}.{fmt}"'})


# ---------------- Future lifecycle hand-off contract ----------------
@router.get("/v1/lifecycle/assessments/{run_id}/handoff")
async def lifecycle_handoff(run_id: str, user=Depends(current_user)):
    """Stable contract for future modules (Architecture Designer, BOM, IaC). Only reviewed assessments are released."""
    r = await _run(run_id, user)
    if r["status"] != "Reviewed":
        raise HTTPException(409, "Only architect-reviewed assessments are available to downstream lifecycle modules")
    a = r["agents"]
    hd = r.get("human_decision") or {}
    recs = await app_records(r["app_id"])
    deps = await db.application_dependencies.find({"$or": [{"source_app_id": r["app_id"]}, {"target_app_id": r["app_id"]}]}, {"_id": 0}).to_list(500)
    return {"contract_version": "1.0", "run_id": run_id, "app_id": r["app_id"], "program_id": r["program_id"], "assessment_version": r["version"],
            "disposition": hd.get("disposition") or a["disposition"]["primary"], "disposition_origin": "human" if hd else "ai",
            "target_cloud": hd.get("cloud") or a["cloud"]["preferred"], "target_platform": hd.get("platform") or ((a["platform"] or {}).get("selected") or {}).get("service"),
            "infrastructure": recs["infrastructure"], "databases": recs["database"], "network_flows": recs["network"], "dependencies": deps,
            "findings": a["technical"]["findings"], "governance": a["governance"], "next_lifecycle_stages": [
                "disposition_architecture_approval", "architecture_designer", "infrastructure_bom", "terraform", "deployment_pipelines"]}
