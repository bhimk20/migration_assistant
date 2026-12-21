import io
import os
from typing import Optional, List, Any
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from app.assessment.config import get_max_upload_mb
from app.assessment.store import db, fs, now, new_id, strip, audit, encrypt, decrypt
from app.assessment.auth import current_user, require, program_scope, check_program, load_app
from app.assessment.extraction import ALLOWED_EXT, ext_of, extract_content, build_index, normalize_value
from app.assessment.questionnaires import RECORD_COLLECTIONS, TYPES
from app.assessment.services import (current_templates, store_document, upsert_answer, refresh_status, answers_map)
from app.assessment.connectors import ADAPTERS, REQUIRED, PERMISSION_NOTES, ConnectorError

router = APIRouter(prefix="/assessment", tags=["assessment"])
MAX_BYTES = get_max_upload_mb() * 1024 * 1024


# ---------------- Documents ----------------
@router.post("/documents")
async def upload_documents(program_id: str = Form(...), app_id: Optional[str] = Form(None), category: str = Form("general"),
                           files: List[UploadFile] = File(...), user=Depends(require("doc.upload"))):
    check_program(user, program_id)
    if app_id:
        app = await load_app(app_id, user)
        if app["program_id"] != program_id:
            raise HTTPException(400, "Application does not belong to the program")
    out = []
    for f in files:
        name = os.path.basename(f.filename or "upload")
        if ext_of(name) not in ALLOWED_EXT - {"html"}:
            out.append({"filename": name, "error": "File type not allowed"})
            continue
        data = await f.read()
        if len(data) > MAX_BYTES:
            out.append({"filename": name, "error": f"File exceeds {MAX_BYTES // 1048576} MB limit"})
            continue
        if not data:
            out.append({"filename": name, "error": "Empty file"})
            continue
        doc, result = await store_document(program_id, app_id or None, category, name, data, user)
        out.append({"document": doc, "result": result})
    return out


@router.get("/documents")
async def list_documents(program_id: Optional[str] = None, app_id: Optional[str] = None, user=Depends(current_user)):
    q = program_scope(user)
    if program_id:
        check_program(user, program_id)
        q["program_id"] = program_id
    if app_id:
        q["app_id"] = app_id
    return await db.documents.find(q, {"_id": 0, "content_preview": 0}).sort("uploaded_at", -1).to_list(1000)


async def _doc(doc_id, user):
    d = await db.documents.find_one({"id": doc_id, **program_scope(user)}, {"_id": 0})
    if not d:
        raise HTTPException(404, "Document not found")
    return d


@router.get("/documents/{doc_id}")
async def get_document(doc_id: str, user=Depends(current_user)):
    return await _doc(doc_id, user)


@router.get("/documents/{doc_id}/download")
async def download_document(doc_id: str, user=Depends(current_user)):
    d = await _doc(doc_id, user)
    data = await fs.read_bytes(d["content_ref"])
    await audit(user, "document.download", "document", doc_id, d["program_id"])
    return StreamingResponse(io.BytesIO(data), media_type="application/octet-stream",
                             headers={"Content-Disposition": f'attachment; filename="{d["filename"]}"'})


# ---------------- Extractions & validation ----------------
@router.get("/extractions")
async def list_extractions(program_id: Optional[str] = None, app_id: Optional[str] = None, document_id: Optional[str] = None,
                           status: Optional[str] = None, user=Depends(current_user)):
    q = program_scope(user)
    if program_id:
        check_program(user, program_id)
    for k, v in {"program_id": program_id, "app_id": app_id, "document_id": document_id, "status": status}.items():
        if v:
            q[k] = v
    return await db.document_extractions.find(q, {"_id": 0}).sort("extracted_at", -1).to_list(2000)


class DecisionIn(BaseModel):
    note: str = ""


async def _ext(ext_id, user):
    e = await db.document_extractions.find_one({"id": ext_id, **program_scope(user)}, {"_id": 0})
    if not e:
        raise HTTPException(404, "Extraction not found")
    if not e.get("app_id") or e["question_key"].startswith("record:"):
        raise HTTPException(400, "Only questionnaire field extractions linked to an application can be validated here")
    return e


@router.post("/extractions/{ext_id}/accept")
async def accept_extraction(ext_id: str, body: DecisionIn, user=Depends(require("extraction.validate"))):
    e = await _ext(ext_id, user)
    app = await load_app(e["app_id"], user)
    ev = await db.evidence_references.find_one({"id": e["evidence_id"]}, {"_id": 0})
    source = "architect_validated" if user["role"] in ("solution_architect", "platform_admin") else "extracted"
    cur = await db.questionnaire_answers.find_one({"app_id": app["id"], "question_key": e["question_key"]}, {"_id": 0})
    has_ev = cur and any(x.get("id") == e["evidence_id"] for x in cur.get("evidence", []))
    await upsert_answer(app, e["template_key"], e["question_key"], e["extracted_value"], user, source, "validated", None if has_ev else [ev])
    await db.document_extractions.update_one({"id": ext_id}, {"$set": {"status": "accepted", "decided_by": user["email"], "decided_at": now(), "note": body.note, "previous_status": e["status"]}})
    await db.document_extractions.update_many({"app_id": app["id"], "question_key": e["question_key"], "status": "conflict", "id": {"$ne": ext_id}},
                                              {"$set": {"status": "superseded_by_decision"}})
    await audit(user, "extraction.accept", "extraction", ext_id, app["program_id"], {"app_id": app["id"], "field": e["question_key"], "previous": e.get("existing_value"), "value": e["extracted_value"]})
    await refresh_status(app["id"])
    return {"ok": True}


@router.post("/extractions/{ext_id}/reject")
async def reject_extraction(ext_id: str, body: DecisionIn, user=Depends(require("extraction.validate"))):
    e = await _ext(ext_id, user)
    cur = await db.questionnaire_answers.find_one({"app_id": e["app_id"], "question_key": e["question_key"]}, {"_id": 0})
    if e["status"] == "populated" and cur and cur.get("validation_status") != "validated" and cur.get("source_type") == "extracted":
        await db.questionnaire_answers.update_one({"id": cur["id"]}, {"$set": {"value": None, "updated_by": user["email"], "updated_at": now()},
                                                                      "$pull": {"evidence": {"id": e["evidence_id"]}}})
    elif e["status"] == "conflict" and cur:
        await db.questionnaire_answers.update_one({"id": cur["id"]}, {"$set": {"validation_status": "validated", "updated_by": user["email"], "updated_at": now()}})
    await db.document_extractions.update_one({"id": ext_id}, {"$set": {"status": "rejected", "decided_by": user["email"], "decided_at": now(), "note": body.note, "previous_status": e["status"]}})
    await audit(user, "extraction.reject", "extraction", ext_id, e["program_id"], {"app_id": e["app_id"], "field": e["question_key"]})
    await refresh_status(e["app_id"])
    return {"ok": True}


# ---------------- Questionnaire templates ----------------
@router.get("/questionnaire-templates")
async def list_templates(user=Depends(current_user)):
    return await current_templates()


@router.get("/questionnaire-templates/{key}/versions")
async def template_versions(key: str, user=Depends(current_user)):
    return await db.questionnaire_versions.find({"template_key": key}, {"_id": 0}).sort("version", -1).to_list(100)


class QuestionIn(BaseModel):
    key: str = Field(pattern=r"^[a-z][a-z0-9_]{1,60}$")
    label: str = Field(min_length=2)
    type: str
    required: bool = False
    options: List[str] = []
    aliases: List[str] = []
    category: str = ""


class VersionIn(BaseModel):
    questions: List[QuestionIn]
    notes: str = ""


async def _new_version(key, questions, notes, user):
    t = await db.questionnaire_templates.find_one({"key": key}, {"_id": 0})
    if not t:
        raise HTTPException(404, "Template not found")
    keys = [q["key"] for q in questions]
    if len(keys) != len(set(keys)):
        raise HTTPException(400, "Question IDs must be unique")
    bad = [q["key"] for q in questions if q["type"] not in TYPES]
    if bad:
        raise HTTPException(400, f"Invalid input type for: {', '.join(bad)}")
    version = t["current_version"] + 1
    await db.questionnaire_versions.insert_one({"id": new_id("qv_"), "template_key": key, "version": version, "questions": questions,
                                                "notes": notes, "created_at": now(), "created_by": user["email"]})
    await db.questionnaire_templates.update_one({"key": key}, {"$set": {"current_version": version}})
    await audit(user, "template.version", "questionnaire_template", key, details={"version": version, "questions": len(questions)})
    return {"key": key, "version": version}


@router.post("/questionnaire-templates/{key}/versions")
async def create_template_version(key: str, body: VersionIn, user=Depends(require("template.manage"))):
    return await _new_version(key, [q.model_dump() for q in body.questions], body.notes, user)


@router.get("/questionnaire-templates/{key}/export")
async def export_template(key: str, user=Depends(current_user)):
    from openpyxl import Workbook
    t = next((t for t in await current_templates() if t["key"] == key), None)
    if not t:
        raise HTTPException(404, "Template not found")
    wb = Workbook()
    ws = wb.active
    ws.title = key[:31]
    ws.append(["Question ID", "Question", "Input type", "Required", "Options", "Aliases", "Category"])
    for q in t["questions"]:
        ws.append([q["key"], q["label"], q["type"], "Yes" if q["required"] else "No", "; ".join(q.get("options", [])), "; ".join(q.get("aliases", [])), q.get("category", "")])
    buf = io.BytesIO()
    wb.save(buf)
    return StreamingResponse(io.BytesIO(buf.getvalue()), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                             headers={"Content-Disposition": f'attachment; filename="{key}_template_v{t["current_version"]}.xlsx"'})


@router.post("/questionnaire-templates/{key}/import")
async def import_template(key: str, file: UploadFile = File(...), user=Depends(require("template.manage"))):
    from openpyxl import load_workbook
    try:
        ws = load_workbook(io.BytesIO(await file.read()), read_only=True).active
        rows = list(ws.iter_rows(values_only=True))[1:]
    except Exception:
        raise HTTPException(400, "File must be an .xlsx exported from AMIP")
    split = lambda v: [x.strip() for x in str(v or "").split(";") if x.strip()]
    questions = [QuestionIn(key=str(r[0]).strip(), label=str(r[1]).strip(), type=str(r[2]).strip(), required=str(r[3]).lower().startswith("y"),
                            options=split(r[4]), aliases=split(r[5]), category=str(r[6] or "") if len(r) > 6 else "").model_dump()
                 for r in rows if r and r[0]]
    return await _new_version(key, questions, f"Imported from {file.filename}", user)


# ---------------- Answers ----------------
@router.get("/applications/{app_id}/answers")
async def get_answers(app_id: str, user=Depends(current_user)):
    await load_app(app_id, user)
    return list((await answers_map(app_id)).values())


class AnswerIn(BaseModel):
    template_key: str
    question_key: str
    value: Any = None
    comments: Optional[str] = None
    source_reference: Optional[str] = None
    evidence_document_id: Optional[str] = None


@router.put("/applications/{app_id}/answers")
async def put_answer(app_id: str, body: AnswerIn, user=Depends(require("answer.edit"))):
    app = await load_app(app_id, user)
    tpl = next((t for t in await current_templates() if t["key"] == body.template_key and t["mode"] == "answers"), None)
    q = tpl and next((q for q in tpl["questions"] if q["key"] == body.question_key), None)
    if not q:
        raise HTTPException(400, "Unknown question")
    value = body.value
    if isinstance(value, str):
        value = value.strip()[:5000]
        if q["type"] == "numeric" and value not in ("", "Not Applicable", "Unknown / To Be Confirmed"):
            try:
                value = float(value) if "." in value else int(value)
            except ValueError:
                raise HTTPException(400, f"{q['label']} must be numeric")
    if body.evidence_document_id:
        await _doc(body.evidence_document_id, user)
    await upsert_answer(app, body.template_key, body.question_key, value, user, comments=body.comments,
                        source_reference=body.source_reference, evidence_document_id=body.evidence_document_id)
    await audit(user, "answer.update", "answer", body.question_key, app["program_id"], {"app_id": app_id, "field": body.question_key})
    await refresh_status(app_id)
    return (await answers_map(app_id))[body.question_key]


@router.post("/applications/{app_id}/answers/{question_key}/validate")
async def validate_answer(app_id: str, question_key: str, user=Depends(require("extraction.validate"))):
    app = await load_app(app_id, user)
    a = await db.questionnaire_answers.find_one({"app_id": app_id, "question_key": question_key})
    if not a:
        raise HTTPException(404, "Answer not found")
    upd = {"validation_status": "validated", "validated_by": user["email"], "validated_at": now()}
    if user["role"] in ("solution_architect", "platform_admin"):
        upd["source_type"] = "architect_validated"
    await db.questionnaire_answers.update_one({"id": a["id"]}, {"$set": upd})
    await audit(user, "answer.validate", "answer", question_key, app["program_id"], {"app_id": app_id})
    await refresh_status(app_id)
    return {"ok": True}


# ---------------- Records (infrastructure, database, network) ----------------
def _coll(kind):
    if kind not in RECORD_COLLECTIONS:
        raise HTTPException(404, "Unknown record type")
    return db[RECORD_COLLECTIONS[kind]]


class RecordIn(BaseModel):
    values: dict
    validation_status: Optional[str] = None


async def _clean_values(kind, values):
    tpl = next(t for t in await current_templates() if t["key"] == kind)
    qs = {q["key"]: q for q in tpl["questions"]}
    out = {k: normalize_value(qs[k], str(v)) if v not in (None, "") else None for k, v in values.items() if k in qs}
    missing = [qs[k]["label"] for k, q in qs.items() if q["required"] and not out.get(k)]
    if missing:
        raise HTTPException(400, f"Required: {', '.join(missing)}")
    return out


@router.get("/applications/{app_id}/records/{kind}")
async def list_records(app_id: str, kind: str, user=Depends(current_user)):
    await load_app(app_id, user)
    return await _coll(kind).find({"app_id": app_id}, {"_id": 0}).to_list(1000)


@router.get("/records/{kind}")
async def program_records(kind: str, program_id: Optional[str] = None, user=Depends(current_user)):
    q = program_scope(user)
    if program_id:
        check_program(user, program_id)
        q["program_id"] = program_id
    return await _coll(kind).find(q, {"_id": 0}).to_list(5000)


@router.post("/applications/{app_id}/records/{kind}")
async def create_record(app_id: str, kind: str, body: RecordIn, user=Depends(require("record.edit"))):
    app = await load_app(app_id, user)
    vals = await _clean_values(kind, body.values)
    doc = {"id": new_id("rec_"), "app_id": app_id, "program_id": app["program_id"], **vals, "source_type": "user_provided",
           "validation_status": "unvalidated", "evidence": [], "updated_by": user["email"], "updated_at": now()}
    await _coll(kind).insert_one(dict(doc))
    await audit(user, f"{kind}.create", kind, doc["id"], app["program_id"], {"app_id": app_id})
    await refresh_status(app_id)
    return strip(doc)


@router.put("/applications/{app_id}/records/{kind}/{rec_id}")
async def update_record(app_id: str, kind: str, rec_id: str, body: RecordIn, user=Depends(require("record.edit"))):
    app = await load_app(app_id, user)
    vals = await _clean_values(kind, body.values)
    upd = {**vals, "updated_by": user["email"], "updated_at": now()}
    if body.validation_status in ("validated", "unvalidated"):
        upd["validation_status"] = body.validation_status
    res = await _coll(kind).update_one({"id": rec_id, "app_id": app_id}, {"$set": upd})
    if not res.matched_count:
        raise HTTPException(404, "Record not found")
    await audit(user, f"{kind}.update", kind, rec_id, app["program_id"], {"app_id": app_id})
    await refresh_status(app_id)
    return strip(await _coll(kind).find_one({"id": rec_id}))


@router.delete("/applications/{app_id}/records/{kind}/{rec_id}")
async def delete_record(app_id: str, kind: str, rec_id: str, user=Depends(require("record.edit"))):
    app = await load_app(app_id, user)
    rec = await _coll(kind).find_one({"id": rec_id, "app_id": app_id}, {"_id": 0})
    if not rec:
        raise HTTPException(404, "Record not found")
    await _coll(kind).delete_one({"id": rec_id})
    await audit(user, f"{kind}.delete", kind, rec_id, app["program_id"], {"app_id": app_id, "snapshot": rec})
    await refresh_status(app_id)
    return {"ok": True}


@router.post("/programs/{program_id}/infrastructure/import")
async def import_infrastructure(program_id: str, file: UploadFile = File(...), app_id: Optional[str] = Form(None), user=Depends(require("record.edit"))):
    check_program(user, program_id)
    name = os.path.basename(file.filename or "inventory")
    if ext_of(name) not in ("csv", "xlsx", "xls"):
        raise HTTPException(400, "Inventory import accepts CSV, XLSX or XLS")
    data = await file.read()
    if len(data) > MAX_BYTES:
        raise HTTPException(400, "File too large")
    tpls = await current_templates()
    _, rec_idx = build_index(tpls)
    idx = rec_idx["infrastructure"]
    from app.assessment.extraction import norm
    content = extract_content(name, data)
    apps = await db.applications.find({"program_id": program_id}, {"_id": 0}).to_list(2000)
    by_name = {norm(a["name"]): a for a in apps} | {norm(a["app_code"]): a for a in apps}
    created, duplicates, unmapped, conflicts = [], [], [], []
    for table in content["tables"]:
        rows = [r for r in table["rows"] if any(r)]
        if not rows:
            continue
        cmap = {c: idx[norm(h)] for c, h in enumerate(rows[0]) if norm(h) in idx}
        if "server_name" not in {q["key"] for q in cmap.values()}:
            continue
        for r_i, row in enumerate(rows[1:], 2):
            vals = {q["key"]: normalize_value(q, row[c]) for c, q in cmap.items() if c < len(row) and row[c]}
            if not vals.get("server_name"):
                continue
            target = by_name.get(norm(vals.get("app_hosted", ""))) or (next((a for a in apps if a["id"] == app_id), None) if app_id else None)
            existing = await db.infrastructure_components.find_one({"program_id": program_id, "server_name": vals["server_name"]}, {"_id": 0})
            if existing:
                diff = {k: [existing.get(k), v] for k, v in vals.items() if str(existing.get(k) or "") != str(v)}
                (conflicts if diff else duplicates).append({"server_name": vals["server_name"], "row": r_i, "differences": diff})
                continue
            if not target:
                unmapped.append({"server_name": vals["server_name"], "row": r_i})
            doc = {"id": new_id("rec_"), "program_id": program_id, "app_id": target["id"] if target else None, **vals,
                   "source_type": "inventory_discovered", "validation_status": "unvalidated",
                   "evidence": [{"document_name": name, "location": f"{table['location']}, row {r_i}", "method": "inventory import"}],
                   "updated_by": user["email"], "updated_at": now()}
            await db.infrastructure_components.insert_one(doc)
            created.append(vals["server_name"])
    await audit(user, "infrastructure.import", "infrastructure", None, program_id, {"file": name, "created": len(created), "conflicts": len(conflicts)})
    for a in {x["app_id"] for x in await db.infrastructure_components.find({"program_id": program_id, "server_name": {"$in": created}}).to_list(5000) if x.get("app_id")}:
        await refresh_status(a)
    return {"created": created, "duplicates": duplicates, "conflicts": conflicts, "unmapped": unmapped}


class AssignIn(BaseModel):
    app_id: Optional[str] = None


@router.patch("/records/infrastructure/{rec_id}/assign")
async def assign_server(rec_id: str, body: AssignIn, user=Depends(require("record.edit"))):
    rec = await db.infrastructure_components.find_one({"id": rec_id, **program_scope(user)}, {"_id": 0})
    if not rec:
        raise HTTPException(404, "Server not found")
    if body.app_id:
        app = await load_app(body.app_id, user)
        if app["program_id"] != rec["program_id"]:
            raise HTTPException(400, "Application belongs to another program")
    await db.infrastructure_components.update_one({"id": rec_id}, {"$set": {"app_id": body.app_id}})
    await audit(user, "infrastructure.assign", "infrastructure", rec_id, rec["program_id"], {"app_id": body.app_id})
    for a in {body.app_id, rec.get("app_id")} - {None}:
        await refresh_status(a)
    return {"ok": True}


# ---------------- Dependencies ----------------
class DependencyIn(BaseModel):
    target_app_id: Optional[str] = None
    target_name: str = Field(min_length=2)
    target_type: str = "Application"
    direction: str = "Outbound"
    protocol: str = ""
    port: str = ""
    data_exchanged: str = ""
    business_purpose: str = ""
    hosting_environment: str = ""
    current_cloud: str = "Unknown"
    target_cloud: str = ""
    criticality: str = "Medium"
    latency_sensitive: str = "Unknown"
    evidence: str = ""
    classification: str = "To Be Confirmed"
    validation_status: str = "unvalidated"


DEP_CLASSES = {"Confirmed", "Inferred", "To Be Confirmed"}


async def _dep_payload(app, body, user):
    if body.classification not in DEP_CLASSES:
        raise HTTPException(400, "Classification must be Confirmed, Inferred or To Be Confirmed")
    data = body.model_dump()
    if body.target_app_id:
        tgt = await load_app(body.target_app_id, user)
        if tgt["program_id"] != app["program_id"]:
            raise HTTPException(400, "Target application must be in the same program")
        data["target_name"] = tgt["name"]
    return data


async def _dep_counts(program_id):
    for a in await db.applications.find({"program_id": program_id}, {"id": 1}).to_list(2000):
        n = await db.application_dependencies.count_documents({"$or": [{"source_app_id": a["id"]}, {"target_app_id": a["id"]}]})
        await db.applications.update_one({"id": a["id"]}, {"$set": {"dependency_count": n}})


@router.get("/applications/{app_id}/dependencies")
async def app_dependencies(app_id: str, user=Depends(current_user)):
    await load_app(app_id, user)
    return await db.application_dependencies.find({"$or": [{"source_app_id": app_id}, {"target_app_id": app_id}]}, {"_id": 0}).to_list(500)


@router.post("/applications/{app_id}/dependencies")
async def create_dependency(app_id: str, body: DependencyIn, user=Depends(require("record.edit"))):
    app = await load_app(app_id, user)
    doc = {"id": new_id("dep_"), "program_id": app["program_id"], "source_app_id": app_id, **(await _dep_payload(app, body, user)),
           "updated_by": user["email"], "updated_at": now()}
    await db.application_dependencies.insert_one(dict(doc))
    await _dep_counts(app["program_id"])
    await audit(user, "dependency.create", "dependency", doc["id"], app["program_id"], {"app_id": app_id, "target": doc["target_name"]})
    return strip(doc)


@router.put("/dependencies/{dep_id}")
async def update_dependency(dep_id: str, body: DependencyIn, user=Depends(require("record.edit"))):
    dep = await db.application_dependencies.find_one({"id": dep_id, **program_scope(user)}, {"_id": 0})
    if not dep:
        raise HTTPException(404, "Dependency not found")
    app = await load_app(dep["source_app_id"], user)
    await db.application_dependencies.update_one({"id": dep_id}, {"$set": {**(await _dep_payload(app, body, user)), "updated_by": user["email"], "updated_at": now()}})
    await audit(user, "dependency.update", "dependency", dep_id, dep["program_id"], {"app_id": dep["source_app_id"]})
    return strip(await db.application_dependencies.find_one({"id": dep_id}))


@router.delete("/dependencies/{dep_id}")
async def delete_dependency(dep_id: str, user=Depends(require("record.edit"))):
    dep = await db.application_dependencies.find_one({"id": dep_id, **program_scope(user)}, {"_id": 0})
    if not dep:
        raise HTTPException(404, "Dependency not found")
    await db.application_dependencies.delete_one({"id": dep_id})
    await _dep_counts(dep["program_id"])
    await audit(user, "dependency.delete", "dependency", dep_id, dep["program_id"], {"app_id": dep["source_app_id"], "snapshot": dep})
    return {"ok": True}


@router.get("/programs/{program_id}/dependency-graph")
async def dependency_graph(program_id: str, user=Depends(current_user)):
    check_program(user, program_id)
    apps = await db.applications.find({"program_id": program_id}, {"_id": 0, "id": 1, "name": 1, "current_hosting": 1, "criticality": 1}).to_list(2000)
    deps = await db.application_dependencies.find({"program_id": program_id}, {"_id": 0}).to_list(5000)
    nodes = {a["id"]: {"id": a["id"], "label": a["name"], "kind": "application", "cloud": a.get("current_hosting"), "criticality": a.get("criticality")} for a in apps}
    edges = []
    for d in deps:
        tid = d.get("target_app_id") or f"ext:{d['target_name']}"
        if tid not in nodes:
            nodes[tid] = {"id": tid, "label": d["target_name"], "kind": d.get("target_type", "Service"), "cloud": d.get("current_cloud")}
        src, tgt = (tid, d["source_app_id"]) if d.get("direction") == "Inbound" else (d["source_app_id"], tid)
        edges.append({"id": d["id"], "source": src, "target": tgt, "direction": d.get("direction"), "protocol": d.get("protocol"), "port": d.get("port"),
                      "criticality": d.get("criticality"), "classification": d.get("classification"), "latency_sensitive": d.get("latency_sensitive")})
    matrix = {"apps": [{"id": a["id"], "name": a["name"]} for a in apps],
              "cells": [{"source": d["source_app_id"], "target": d.get("target_app_id"), "classification": d.get("classification"), "criticality": d.get("criticality")} for d in deps if d.get("target_app_id")]}
    return {"nodes": list(nodes.values()), "edges": edges, "matrix": matrix}


# ---------------- Integrations ----------------
class IntegrationIn(BaseModel):
    config: dict
    secret: Optional[str] = None


def _public_conn(c):
    return {k: v for k, v in c.items() if k != "secret_ref"} | {"secret_configured": bool(c.get("secret_ref"))}


@router.get("/programs/{program_id}/integrations")
async def list_integrations(program_id: str, user=Depends(current_user)):
    check_program(user, program_id)
    out = []
    for kind in ADAPTERS:
        c = await db.integration_connections.find_one({"program_id": program_id, "type": kind}, {"_id": 0})
        out.append(_public_conn(c) if c else {"type": kind, "program_id": program_id, "status": "Not configured", "config": {}, "secret_configured": False})
        out[-1]["required_fields"] = REQUIRED[kind]
        out[-1]["fields"] = ADAPTERS[kind]["fields"]
        out[-1]["permissions_note"] = PERMISSION_NOTES[kind]
    return out


@router.put("/programs/{program_id}/integrations/{kind}")
async def save_integration(program_id: str, kind: str, body: IntegrationIn, user=Depends(require("integration.manage"))):
    check_program(user, program_id)
    if kind not in ADAPTERS:
        raise HTTPException(404, "Unknown integration")
    cfg = {k: str(body.config.get(k, "")).strip() for k in ADAPTERS[kind]["fields"]}
    for url_key in ("site_url", "base_url"):
        if cfg.get(url_key) and not cfg[url_key].startswith("https://"):
            raise HTTPException(400, f"{url_key} must be an https:// URL")
    if kind == "confluence" and cfg["deployment"] not in ("cloud", "datacenter"):
        raise HTTPException(400, "Deployment type must be cloud or datacenter")
    existing = await db.integration_connections.find_one({"program_id": program_id, "type": kind}, {"_id": 0})
    secret_ref = existing.get("secret_ref") if existing else None
    if body.secret:
        secret_ref = secret_ref or new_id("sec_")
        await db.integration_secrets.update_one({"id": secret_ref}, {"$set": {"id": secret_ref, "ciphertext": encrypt(body.secret), "updated_at": now()}}, upsert=True)
    missing = [f for f in REQUIRED[kind] if not cfg.get(f)]
    status = "Incomplete configuration" if missing or not secret_ref else "Configured — not tested"
    doc = {"id": existing["id"] if existing else new_id("int_"), "program_id": program_id, "type": kind, "config": cfg, "secret_ref": secret_ref,
           "status": status, "last_error": None, "updated_at": now(), "updated_by": user["email"]}
    await db.integration_connections.update_one({"program_id": program_id, "type": kind}, {"$set": doc}, upsert=True)
    await audit(user, "integration.configure", "integration", doc["id"], program_id, {"type": kind, "secret_updated": bool(body.secret)})
    return _public_conn(doc)


async def _conn(program_id, kind, user):
    check_program(user, program_id)
    c = await db.integration_connections.find_one({"program_id": program_id, "type": kind}, {"_id": 0})
    if not c or not c.get("secret_ref"):
        raise HTTPException(400, "Integration not configured")
    sec = await db.integration_secrets.find_one({"id": c["secret_ref"]})
    return c, decrypt(sec["ciphertext"])


@router.post("/programs/{program_id}/integrations/{kind}/test")
async def test_integration(program_id: str, kind: str, user=Depends(require("integration.manage"))):
    c, secret = await _conn(program_id, kind, user)
    try:
        info = await ADAPTERS[kind]["test"](c["config"], secret)
        upd = {"status": "Connected", "last_error": None, "connection_info": info}
    except (ConnectorError, Exception) as e:
        msg = str(e) if isinstance(e, ConnectorError) else f"Endpoint not reachable from the application backend ({type(e).__name__})"
        upd = {"status": "Connection failed", "last_error": msg[:300]}
    upd["last_tested_at"] = now()
    await db.integration_connections.update_one({"id": c["id"]}, {"$set": upd})
    await audit(user, "integration.test", "integration", c["id"], program_id, {"type": kind, "status": upd["status"]})
    return upd


@router.get("/programs/{program_id}/integrations/{kind}/browse")
async def browse_integration(program_id: str, kind: str, item_id: Optional[str] = None, user=Depends(require("integration.ingest"))):
    c, secret = await _conn(program_id, kind, user)
    try:
        return await ADAPTERS[kind]["browse"](c["config"], secret, item_id)
    except ConnectorError as e:
        raise HTTPException(502, str(e))
    except Exception as e:
        raise HTTPException(502, f"Source not reachable ({type(e).__name__})")


class IngestIn(BaseModel):
    items: List[str]
    app_id: Optional[str] = None
    category: str = "general"


@router.post("/programs/{program_id}/integrations/{kind}/ingest")
async def ingest_integration(program_id: str, kind: str, body: IngestIn, user=Depends(require("integration.ingest"))):
    c, secret = await _conn(program_id, kind, user)
    if body.app_id and (await load_app(body.app_id, user))["program_id"] != program_id:
        raise HTTPException(400, "Application does not belong to this program")
    out = []
    for item in body.items[:25]:
        try:
            name, data, url = await ADAPTERS[kind]["download"](c["config"], secret, item)
            if ext_of(name) not in ALLOWED_EXT:
                out.append({"item": item, "error": "File type not supported"})
                continue
            doc, result = await store_document(program_id, body.app_id, body.category, name, data[:MAX_BYTES], user, source=kind, source_url=url)
            out.append({"item": item, "document": doc, "result": result})
        except Exception as e:
            out.append({"item": item, "error": str(e)[:200]})
    return out
