from typing import Optional, List, Any
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, EmailStr
from app.assessment.config import APP_STATUSES, DISPOSITIONS, is_auth_required
from app.assessment.store import audit, db, new_id, now, strip
from app.assessment.auth import (ROLES, current_user, require, provider, issue_token, permissions_for, hash_password, is_admin,
                  program_scope, check_program, load_app, public_user)
from app.assessment.engine import DEFAULT_RULES, FRAMEWORKS, PROVIDERS, CATEGORIES
from app.assessment.services import refresh_status

router = APIRouter(prefix="/assessment", tags=["assessment"])


class LoginIn(BaseModel):
    email: str
    password: str


@router.post("/auth/login")
async def login(body: LoginIn):
    user = await provider().authenticate(body.email, body.password)
    await audit(user, "auth.login", "user", user["id"])
    return {"token": issue_token(user["id"]), "user": public_user(user) | {"permissions": permissions_for(user["role"])}}


@router.get("/auth/providers")
async def auth_providers():
    return {"providers": [{"id": "local", "label": "Email and password"}],
            "auth_required": is_auth_required(),
            "sso_ready": "Microsoft Entra ID / OIDC provider can be registered in auth.AUTH_PROVIDERS"}


@router.get("/me")
async def me(user=Depends(current_user)):
    return public_user(user) | {"permissions": permissions_for(user["role"])}


class PasswordIn(BaseModel):
    current_password: str
    new_password: str = Field(min_length=10)


@router.post("/me/password")
async def change_password(body: PasswordIn, user=Depends(current_user)):
    full = await db.users.find_one({"id": user["id"]})
    from app.assessment.auth import verify_password
    if not verify_password(body.current_password, full["password_hash"]):
        raise HTTPException(400, "Current password is incorrect")
    await db.users.update_one({"id": user["id"]}, {"$set": {"password_hash": hash_password(body.new_password)}})
    await audit(user, "auth.password_change", "user", user["id"])
    return {"ok": True}


@router.get("/meta")
async def meta(user=Depends(current_user)):
    return {"roles": [{"id": k, "label": v} for k, v in ROLES.items()], "statuses": APP_STATUSES, "dispositions": DISPOSITIONS,
            "providers": PROVIDERS, "platform_categories": CATEGORIES, "criticality": ["Critical", "High", "Medium", "Low"],
            "hosting": ["On-premises", "Azure", "AWS", "GCP"]}


# ---------------- Users ----------------
class UserIn(BaseModel):
    email: EmailStr
    name: str
    role: str
    program_ids: List[str] = []
    password: str = Field(min_length=10)


class UserPatch(BaseModel):
    name: Optional[str] = None
    role: Optional[str] = None
    program_ids: Optional[List[str]] = None
    active: Optional[bool] = None
    password: Optional[str] = Field(default=None, min_length=10)


@router.get("/users")
async def list_users(user=Depends(current_user)):
    q = {} if is_admin(user) else {"program_ids": {"$in": user.get("program_ids", [])}}
    return [public_user(u) for u in await db.users.find(q, {"_id": 0, "password_hash": 0}).sort("email", 1).to_list(1000)]


@router.post("/users")
async def create_user(body: UserIn, user=Depends(require("users.manage"))):
    if body.role not in ROLES:
        raise HTTPException(400, "Unknown role")
    if await db.users.find_one({"email": body.email.lower()}):
        raise HTTPException(409, "User already exists")
    doc = {"id": new_id("usr_"), "email": body.email.lower(), "name": body.name, "role": body.role, "program_ids": body.program_ids,
           "active": True, "password_hash": hash_password(body.password), "created_at": now()}
    await db.users.insert_one(doc)
    await audit(user, "user.create", "user", doc["id"], details={"email": doc["email"], "role": body.role})
    return public_user(doc)


@router.patch("/users/{user_id}")
async def update_user(user_id: str, body: UserPatch, user=Depends(require("users.manage"))):
    target = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not target:
        raise HTTPException(404, "User not found")
    upd = body.model_dump(exclude_none=True)
    if "role" in upd and upd["role"] not in ROLES:
        raise HTTPException(400, "Unknown role")
    demoting = (upd.get("role", "platform_admin") != "platform_admin" or upd.get("active") is False) and target["role"] == "platform_admin"
    if demoting and await db.users.count_documents({"role": "platform_admin", "active": True}) <= 1:
        raise HTTPException(400, "At least one active Platform Administrator is required")
    if "password" in upd:
        upd["password_hash"] = hash_password(upd.pop("password"))
    await db.users.update_one({"id": user_id}, {"$set": upd})
    await audit(user, "user.update", "user", user_id, details={k: v for k, v in upd.items() if k != "password_hash"})
    return public_user(await db.users.find_one({"id": user_id}, {"_id": 0}))


# ---------------- Programs ----------------
class ProgramIn(BaseModel):
    name: str = Field(min_length=3)
    program_code: str = Field(min_length=2)
    business_unit: str = ""
    organization: str = ""
    description: str = ""
    source_environment: str = ""
    target_cloud_preferences: List[str] = []
    cloud_policy_profile: str = ""
    landing_zone_availability: str = ""
    approved_regions: str = ""
    preferred_platform_services: str = ""
    security_standards: str = ""
    compliance_requirements: str = ""
    architecture_standards: str = ""
    technical_contacts: str = ""
    status: str = "Active"


@router.get("/programs")
async def list_programs(user=Depends(current_user)):
    q = {} if is_admin(user) else {"id": {"$in": user.get("program_ids", [])}}
    progs = await db.migration_programs.find(q, {"_id": 0}).sort("created_at", 1).to_list(500)
    for p in progs:
        p["application_count"] = await db.applications.count_documents({"program_id": p["id"]})
    return progs


@router.post("/programs")
async def create_program(body: ProgramIn, user=Depends(require("program.create"))):
    if await db.migration_programs.find_one({"program_code": body.program_code}):
        raise HTTPException(409, "Program identifier already exists")
    doc = {"id": new_id("prg_"), **body.model_dump(), "created_at": now(), "created_by": user["email"], "synthetic": False}
    await db.migration_programs.insert_one(dict(doc))
    if not is_admin(user):
        await db.users.update_one({"id": user["id"]}, {"$addToSet": {"program_ids": doc["id"]}})
    await audit(user, "program.create", "program", doc["id"], doc["id"], {"name": body.name})
    return strip(doc)


@router.get("/programs/{program_id}")
async def get_program(program_id: str, user=Depends(current_user)):
    check_program(user, program_id)
    p = await db.migration_programs.find_one({"id": program_id}, {"_id": 0})
    if not p:
        raise HTTPException(404, "Program not found")
    return p


@router.put("/programs/{program_id}")
async def update_program(program_id: str, body: ProgramIn, user=Depends(require("program.edit"))):
    check_program(user, program_id)
    await db.migration_programs.update_one({"id": program_id}, {"$set": {**body.model_dump(), "updated_at": now()}})
    await audit(user, "program.update", "program", program_id, program_id)
    return await get_program(program_id, user)


# ---------------- Applications ----------------
class AppIn(BaseModel):
    program_id: str
    name: str = Field(min_length=2)
    app_code: str = Field(min_length=2)
    business_unit: str = ""
    owner: str = ""
    description: str = ""
    criticality: str = ""
    current_hosting: str = "On-premises"
    tags: List[str] = []


class AppPatch(BaseModel):
    name: Optional[str] = None
    business_unit: Optional[str] = None
    owner: Optional[str] = None
    description: Optional[str] = None
    criticality: Optional[str] = None
    current_hosting: Optional[str] = None
    tags: Optional[List[str]] = None
    assignees: Optional[List[str]] = None


@router.get("/applications")
async def list_apps(program_id: Optional[str] = None, business_unit: Optional[str] = None, owner: Optional[str] = None,
                    technology: Optional[str] = None, criticality: Optional[str] = None, disposition: Optional[str] = None,
                    target_cloud: Optional[str] = None, status: Optional[str] = None, q: Optional[str] = None, user=Depends(current_user)):
    query = program_scope(user)
    if program_id:
        check_program(user, program_id)
        query["program_id"] = program_id
    for k, v in {"business_unit": business_unit, "owner": owner, "technology": technology, "criticality": criticality,
                 "disposition": disposition, "target_cloud": target_cloud, "status": status}.items():
        if v:
            query[k] = v
    if q:
        query["$or"] = [{"name": {"$regex": q, "$options": "i"}}, {"app_code": {"$regex": q, "$options": "i"}}]
    return await db.applications.find(query, {"_id": 0}).sort("name", 1).to_list(2000)


@router.post("/applications")
async def create_app(body: AppIn, user=Depends(require("app.create"))):
    check_program(user, body.program_id)
    if await db.applications.find_one({"program_id": body.program_id, "app_code": body.app_code}):
        raise HTTPException(409, "Application ID already exists in this program")
    doc = {"id": new_id("app_"), **body.model_dump(), "status": "Draft", "technology": None, "disposition": None,
           "target_cloud": None, "human_disposition": None, "latest_run_id": None, "completeness_pct": 0, "assignees": [],
           "lifecycle_stage": "discovery", "synthetic": False, "created_at": now(), "created_by": user["email"], "dependency_count": 0}
    await db.applications.insert_one(dict(doc))
    from app.assessment.services import upsert_answer
    for k, v in {"app_name": body.name, "app_code": body.app_code, "business_unit": body.business_unit, "business_owner": body.owner,
                 "description": body.description, "business_criticality": body.criticality}.items():
        if v:
            await upsert_answer(doc, "general", k, v, user)
    await refresh_status(doc["id"])
    await audit(user, "application.create", "application", doc["id"], body.program_id, {"name": body.name})
    return await load_app(doc["id"], user)


@router.get("/applications/{app_id}")
async def get_app(app_id: str, user=Depends(current_user)):
    return await load_app(app_id, user)


@router.patch("/applications/{app_id}")
async def patch_app(app_id: str, body: AppPatch, user=Depends(require("app.edit"))):
    app = await load_app(app_id, user)
    upd = body.model_dump(exclude_none=True)
    if "assignees" in upd and user["role"] not in ("platform_admin", "migration_lead"):
        raise HTTPException(403, "Only leads can assign teams")
    await db.applications.update_one({"id": app_id}, {"$set": upd})
    await audit(user, "application.update", "application", app_id, app["program_id"], upd)
    return await load_app(app_id, user)


# ---------------- Dashboard ----------------
@router.get("/dashboard")
async def dashboard(program_id: Optional[str] = None, business_unit: Optional[str] = None, owner: Optional[str] = None,
                    technology: Optional[str] = None, criticality: Optional[str] = None, disposition: Optional[str] = None,
                    target_cloud: Optional[str] = None, status: Optional[str] = None, user=Depends(current_user)):
    apps = await list_apps(program_id, business_unit, owner, technology, criticality, disposition, target_cloud, status, None, user)
    progs = await list_programs(user)
    count = lambda f: sum(1 for a in apps if f(a))
    group = lambda key: [{"name": k or "Not determined", "value": v} for k, v in sorted(
        {x: sum(1 for a in apps if (a.get(key) or None) == x) for x in {a.get(key) or None for a in apps}}.items(), key=lambda kv: -kv[1])]
    assessed = {"Assessment Completed", "Architect Review Required", "Reviewed"}
    filters = {k: sorted({a.get(k) for a in apps if a.get(k)}) for k in ["business_unit", "owner", "technology", "criticality", "disposition", "target_cloud", "status"]}
    return {
        "kpis": {"programs": len(progs), "applications": len(apps),
                 "awaiting_information": count(lambda a: a["status"] in ("Draft", "Data Collection", "Needs Information")),
                 "ready_for_assessment": count(lambda a: a["status"] == "Ready for Assessment"),
                 "assessed": count(lambda a: a["status"] in assessed),
                 "needs_investigation": count(lambda a: a.get("disposition") == "NEEDS_INFORMATION" or a.get("conflict_count", 0) > 0)},
        "by_disposition": group("disposition"), "by_cloud": group("target_cloud"), "by_technology": group("technology"),
        "by_status": [{"name": s, "value": count(lambda a, s=s: a["status"] == s)} for s in APP_STATUSES],
        "critical_apps": [a for a in apps if a.get("criticality") == "Critical"][:10],
        "high_dependency_apps": sorted([a for a in apps if a.get("dependency_count", 0) >= 3], key=lambda a: -a.get("dependency_count", 0))[:10],
        "progress_pct": round(100 * count(lambda a: a["status"] in assessed) / len(apps)) if apps else 0,
        "filters": filters, "programs": [{"id": p["id"], "name": p["name"]} for p in progs],
    }


# ---------------- Info requests (missing information) ----------------
class InfoRequestIn(BaseModel):
    fields: List[str]
    message: str = Field(min_length=3)
    assignee_id: Optional[str] = None


@router.post("/applications/{app_id}/info-requests")
async def create_info_request(app_id: str, body: InfoRequestIn, user=Depends(require("info_request.create"))):
    app = await load_app(app_id, user)
    doc = {"id": new_id("ir_"), "app_id": app_id, "app_name": app["name"], "program_id": app["program_id"], "fields": body.fields,
           "message": body.message, "assignee_id": body.assignee_id, "status": "Open", "created_by": user["email"], "created_at": now()}
    await db.info_requests.insert_one(dict(doc))
    await audit(user, "info_request.create", "info_request", doc["id"], app["program_id"], {"fields": body.fields})
    return strip(doc)


@router.get("/info-requests")
async def list_info_requests(app_id: Optional[str] = None, user=Depends(current_user)):
    q = program_scope(user)
    if app_id:
        q["app_id"] = app_id
    return await db.info_requests.find(q, {"_id": 0}).sort("created_at", -1).to_list(500)


class InfoResolveIn(BaseModel):
    response: str = ""


@router.post("/info-requests/{req_id}/resolve")
async def resolve_info_request(req_id: str, body: InfoResolveIn, user=Depends(require("answer.edit"))):
    r = await db.info_requests.find_one({"id": req_id, **program_scope(user)}, {"_id": 0})
    if not r:
        raise HTTPException(404, "Request not found")
    await db.info_requests.update_one({"id": req_id}, {"$set": {"status": "Responded", "response": body.response, "responded_by": user["email"], "responded_at": now()}})
    await audit(user, "info_request.respond", "info_request", req_id, r["program_id"])
    return {"ok": True}


# ---------------- Audit / settings / rules / frameworks ----------------
@router.get("/audit-logs")
async def audit_logs(entity_id: Optional[str] = None, limit: int = Query(200, le=1000), user=Depends(require("audit.view"))):
    q = {} if is_admin(user) else {"program_id": {"$in": user.get("program_ids", [])}}
    if entity_id:
        q["$or"] = [{"entity_id": entity_id}, {"details.app_id": entity_id}]
    return await db.audit_logs.find(q, {"_id": 0}).sort("at", -1).limit(limit).to_list(limit)


@router.get("/applications/{app_id}/history")
async def app_history(app_id: str, user=Depends(current_user)):
    app = await load_app(app_id, user)
    return await db.audit_logs.find({"program_id": app["program_id"], "$or": [{"entity_id": app_id}, {"details.app_id": app_id}]}, {"_id": 0}).sort("at", -1).to_list(300)


DEFAULT_SETTINGS = {"document_retention_days": 730, "extraction_retention_days": 730, "assessment_history_retention_days": 2555,
                    "external_ai_processing_allowed": False, "model_training_prohibited": True,
                    "ai_provider": "None configured — deterministic rule engine in use"}


class SettingsIn(BaseModel):
    document_retention_days: int = Field(ge=30)
    extraction_retention_days: int = Field(ge=30)
    assessment_history_retention_days: int = Field(ge=365)
    external_ai_processing_allowed: bool = False


@router.get("/settings")
async def get_settings(user=Depends(current_user)):
    s = await db.platform_settings.find_one({"id": "global"}, {"_id": 0}) or {}
    return {**DEFAULT_SETTINGS, **s, "model_training_prohibited": True}


@router.put("/settings")
async def put_settings(body: SettingsIn, user=Depends(require("settings.manage"))):
    await db.platform_settings.update_one({"id": "global"}, {"$set": {**body.model_dump(), "updated_at": now(), "updated_by": user["email"]}}, upsert=True)
    await audit(user, "settings.update", "settings", "global", details=body.model_dump())
    return await get_settings(user)


@router.get("/rule-packs")
async def list_rule_packs(user=Depends(current_user)):
    return await db.assessment_rule_packs.find({}, {"_id": 0}).sort("version", -1).to_list(50)


class RulePackIn(BaseModel):
    rules: dict
    notes: str = ""


@router.post("/rule-packs")
async def create_rule_pack(body: RulePackIn, user=Depends(require("rules.manage"))):
    unknown = set(body.rules) - set(DEFAULT_RULES)
    if unknown:
        raise HTTPException(400, f"Unknown rule keys: {', '.join(sorted(unknown))}")
    latest = await db.assessment_rule_packs.find_one({}, sort=[("version", -1)])
    version = (latest["version"] if latest else 0) + 1
    await db.assessment_rule_packs.update_many({}, {"$set": {"active": False}})
    doc = {"id": new_id("rp_"), "version": version, "active": True, "rules": {**DEFAULT_RULES, **body.rules}, "notes": body.notes,
           "created_at": now(), "created_by": user["email"]}
    await db.assessment_rule_packs.insert_one(dict(doc))
    await audit(user, "rule_pack.create", "rule_pack", doc["id"], details={"version": version})
    return strip(doc)


@router.get("/framework-references")
async def framework_refs(user=Depends(current_user)):
    return await db.framework_references.find({}, {"_id": 0}).to_list(100)
