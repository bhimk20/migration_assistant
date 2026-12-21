"""Domain services shared by API routes and seeding (business logic kept out of route handlers)."""

from __future__ import annotations

from typing import Any

from fastapi import HTTPException

from app.assessment.engine import (
    DEFAULT_POLICY,
    DEFAULT_RULES,
    Ctx,
    discovery_agent,
    run_assessment,
)
from app.assessment.extraction import (
    UnsupportedExtraction,
    extract_content,
    injection_warnings,
    map_fields,
    norm,
)
from app.assessment.questionnaires import RECORD_COLLECTIONS
from app.assessment.store import audit, db, fs, new_id, now, strip

ASSESSED_STATES = {
    "Assessment In Progress",
    "Assessment Completed",
    "Architect Review Required",
    "Reviewed",
}


async def current_templates() -> list[dict[str, Any]]:
    out = []
    async for t in db.questionnaire_templates.find({}, {"_id": 0}).sort("order", 1):
        v = await db.questionnaire_versions.find_one(
            {"template_key": t["key"], "version": t["current_version"]}, {"_id": 0}
        )
        out.append({**t, "questions": v["questions"] if v else []})
    return out


async def labels_and_questions() -> tuple[list[dict[str, Any]], dict[str, str], list[dict[str, Any]]]:
    tpls = await current_templates()
    labels: dict[str, str] = {}
    answer_qs: list[dict[str, Any]] = []
    for t in tpls:
        for q in t["questions"]:
            labels.setdefault(q["key"], q["label"])
            if t["mode"] == "answers":
                answer_qs.append({**q, "template_key": t["key"]})
    return tpls, labels, answer_qs


async def active_rules() -> dict[str, Any]:
    rp = await db.assessment_rule_packs.find_one({"active": True}, {"_id": 0})
    return rp or {"version": 0, "rules": DEFAULT_RULES}


async def program_policy(program_id: str) -> dict[str, Any]:
    pol = await db.customer_cloud_policies.find_one({"program_id": program_id}, {"_id": 0})
    return {**DEFAULT_POLICY, **(pol or {}).get("policy", {})}


async def answers_map(app_id: str) -> dict[str, dict[str, Any]]:
    return {
        a["question_key"]: a
        async for a in db.questionnaire_answers.find({"app_id": app_id}, {"_id": 0})
    }


async def app_records(app_id: str) -> dict[str, list[dict[str, Any]]]:
    out: dict[str, list[dict[str, Any]]] = {}
    for kind, coll in RECORD_COLLECTIONS.items():
        out[kind] = await db[coll].find({"app_id": app_id}, {"_id": 0}).to_list(500)
    return out


async def build_context(app: dict[str, Any]) -> dict[str, Any]:
    _tpls, labels, answer_qs = await labels_and_questions()
    rules = await active_rules()
    recs = await app_records(app["id"])
    deps = await db.application_dependencies.find(
        {"$or": [{"source_app_id": app["id"]}, {"target_app_id": app["id"]}]}, {"_id": 0}
    ).to_list(500)
    prog_deps = await db.application_dependencies.find(
        {"program_id": app["program_id"]}, {"_id": 0}
    ).to_list(2000)
    prog_apps = {
        a["id"]: a
        for a in await db.applications.find({"program_id": app["program_id"]}, {"_id": 0}).to_list(
            2000
        )
    }
    conflicts = await db.document_extractions.find(
        {"app_id": app["id"], "status": "conflict"}, {"_id": 0}
    ).to_list(500)
    return {
        "app": app,
        "answers": await answers_map(app["id"]),
        "labels": labels,
        "questions": answer_qs,
        "infra": recs["infrastructure"],
        "databases": recs["database"],
        "network": recs["network"],
        "dependencies": deps,
        "program_dependencies": prog_deps,
        "program_apps": prog_apps,
        "policy": await program_policy(app["program_id"]),
        "rules": rules["rules"],
        "rule_pack_version": rules["version"],
        "conflicts": conflicts,
        "documents_count": await db.documents.count_documents({"app_id": app["id"]}),
    }


async def refresh_status(app_id: str) -> None:
    app = await db.applications.find_one({"id": app_id}, {"_id": 0})
    if not app:
        return
    if app["status"] in ASSESSED_STATES:
        await db.applications.update_one(
            {"id": app_id}, {"$set": {"data_changed_since_assessment": True}}
        )
        return
    ctx = await build_context(app)
    d = discovery_agent(Ctx(ctx))
    has_data = d["required_answered"] > 0 or ctx["documents_count"] > 0
    status = (
        "Draft"
        if not has_data
        else (
            "Ready for Assessment"
            if not d["missing_mandatory"] and not d["conflicts"]
            else ("Needs Information" if d["required_answered"] >= 5 else "Data Collection")
        )
    )
    await db.applications.update_one(
        {"id": app_id},
        {
            "$set": {
                "status": status,
                "completeness_pct": d["completeness_pct"],
                "missing_count": len(d["missing_mandatory"]),
                "conflict_count": len(d["conflicts"]),
            }
        },
    )


SUMMARY_FIELDS = {
    "business_criticality": "criticality",
    "programming_language": "technology",
    "business_owner": "owner",
    "business_unit": "business_unit",
}


async def upsert_answer(
    app: dict[str, Any],
    template_key: str,
    question_key: str,
    value: Any,
    user: dict[str, Any],
    source_type: str = "user_provided",
    validation: str = "unvalidated",
    evidence: list[dict[str, Any]] | None = None,
    comments: str | None = None,
    source_reference: str | None = None,
    evidence_document_id: str | None = None,
) -> None:
    existing = await db.questionnaire_answers.find_one(
        {"app_id": app["id"], "question_key": question_key}, {"_id": 0}
    )
    entry = {
        "value": value,
        "source_type": source_type,
        "validation_status": validation,
        "by": user["email"],
        "at": now(),
    }
    if existing:
        upd: dict[str, Any] = {
            "value": value,
            "source_type": source_type,
            "validation_status": validation,
            "updated_by": user["email"],
            "updated_at": now(),
        }
        if comments is not None:
            upd["comments"] = comments
        if source_reference is not None:
            upd["source_reference"] = source_reference
        if evidence_document_id is not None:
            upd["evidence_document_id"] = evidence_document_id
        ops: dict[str, Any] = {
            "$set": upd,
            "$push": {"history": {"$each": [entry], "$slice": -50}},
        }
        if evidence:
            ops["$push"]["evidence"] = {"$each": evidence}
        await db.questionnaire_answers.update_one({"id": existing["id"]}, ops)
    else:
        await db.questionnaire_answers.insert_one(
            {
                "id": new_id("ans_"),
                "app_id": app["id"],
                "program_id": app["program_id"],
                "template_key": template_key,
                "question_key": question_key,
                "value": value,
                "comments": comments or "",
                "source_reference": source_reference or "",
                "evidence_document_id": evidence_document_id,
                "source_type": source_type,
                "validation_status": validation,
                "evidence": evidence or [],
                "history": [entry],
                "updated_by": user["email"],
                "updated_at": now(),
            }
        )
    if question_key in SUMMARY_FIELDS:
        await db.applications.update_one(
            {"id": app["id"]}, {"$set": {SUMMARY_FIELDS[question_key]: value}}
        )


def same(a: Any, b: Any) -> bool:
    return norm(a) == norm(b)


async def process_document(
    doc: dict[str, Any], data: bytes, user: dict[str, Any]
) -> dict[str, Any]:
    """Validate -> extract -> map -> store evidence -> detect duplicates/conflicts."""
    await db.documents.update_one({"id": doc["id"]}, {"$set": {"processing_status": "Processing"}})
    try:
        content = extract_content(doc["filename"], data)
    except UnsupportedExtraction as e:
        await db.documents.update_one(
            {"id": doc["id"]},
            {
                "$set": {
                    "processing_status": "Stored",
                    "extraction_status": "Not supported",
                    "extraction_message": str(e),
                }
            },
        )
        return {"fields": 0, "records": 0, "message": str(e)}
    except Exception as e:  # noqa: BLE001
        await db.documents.update_one(
            {"id": doc["id"]},
            {
                "$set": {
                    "processing_status": "Failed",
                    "extraction_status": "Failed",
                    "extraction_message": f"Could not parse file: {type(e).__name__}",
                }
            },
        )
        return {"fields": 0, "records": 0, "message": "Could not parse file"}
    warnings = injection_warnings(content)
    tpls = await current_templates()
    fields, records = map_fields(content, tpls)
    app = (
        await db.applications.find_one({"id": doc.get("app_id")}, {"_id": 0})
        if doc.get("app_id")
        else None
    )
    stats = {
        "populated": 0,
        "duplicate": 0,
        "conflict": 0,
        "record_created": 0,
        "record_duplicate": 0,
        "unassigned": 0,
    }
    seen: dict[tuple[str, str], bool] = {}
    for f in fields:
        if (f["question_key"], norm(f["value"])) in seen:
            continue
        seen[(f["question_key"], norm(f["value"]))] = True
        ev = {
            "id": new_id("ev_"),
            "document_id": doc["id"],
            "document_name": doc["filename"],
            "document_version": doc["version"],
            "location": f["location"],
            "excerpt": f["excerpt"],
            "method": f["method"],
            "extracted_at": now(),
            "program_id": doc["program_id"],
            "app_id": doc.get("app_id"),
        }
        await db.evidence_references.insert_one(dict(ev))
        ex: dict[str, Any] = {
            "id": new_id("ext_"),
            "document_id": doc["id"],
            "document_name": doc["filename"],
            "app_id": doc.get("app_id"),
            "program_id": doc["program_id"],
            "template_key": f["template_key"],
            "question_key": f["question_key"],
            "label": f["label"],
            "extracted_value": f["value"],
            "location": f["location"],
            "method": f["method"],
            "excerpt": f["excerpt"],
            "evidence_id": ev["id"],
            "extracted_at": now(),
            "existing_value": None,
        }
        if not app:
            ex["status"] = "unassigned"
        else:
            cur = await db.questionnaire_answers.find_one(
                {"app_id": app["id"], "question_key": f["question_key"]}, {"_id": 0}
            )
            cur_val = cur.get("value") if cur else None
            if cur_val in (None, "", []):
                await upsert_answer(
                    app, f["template_key"], f["question_key"], f["value"], user, "extracted", "unvalidated", [ev]
                )
                ex["status"] = "populated"
            elif same(cur_val, f["value"]):
                await db.questionnaire_answers.update_one(
                    {"id": cur["id"]}, {"$push": {"evidence": ev}}
                )
                ex["status"] = "duplicate"
                ex["existing_value"] = cur_val
            else:
                ex["status"] = "conflict"
                ex["existing_value"] = cur_val
                ex["existing_source_type"] = cur.get("source_type")
                ex["existing_validation_status"] = cur.get("validation_status")
        stats[ex["status"]] += 1
        await db.document_extractions.insert_one(ex)
    for r in records:
        coll = RECORD_COLLECTIONS[r["template_key"]]
        name_key = {
            "infrastructure": "server_name",
            "database": "db_name",
            "network": "source_system",
        }[r["template_key"]]
        ev_rec = {
            "document_id": doc["id"],
            "document_name": doc["filename"],
            "location": r["location"],
            "method": r["method"],
        }
        status = "record_created"
        if app:
            q: dict[str, Any] = {
                "program_id": doc["program_id"],
                name_key: r["values"].get(name_key),
            }
            if r["template_key"] == "network":
                q["destination_system"] = r["values"].get("destination_system")
            if r["values"].get(name_key) and await db[coll].find_one(q):
                status = "record_duplicate"
            else:
                await db[coll].insert_one(
                    {
                        "id": new_id("rec_"),
                        "app_id": app["id"],
                        "program_id": app["program_id"],
                        **r["values"],
                        "source_type": "extracted",
                        "validation_status": "unvalidated",
                        "evidence": [ev_rec],
                        "updated_by": user["email"],
                        "updated_at": now(),
                    }
                )
        else:
            status = "unassigned"
        stats[status] += 1
        await db.document_extractions.insert_one(
            {
                "id": new_id("ext_"),
                "document_id": doc["id"],
                "document_name": doc["filename"],
                "app_id": doc.get("app_id"),
                "program_id": doc["program_id"],
                "template_key": r["template_key"],
                "question_key": f"record:{r['template_key']}",
                "label": f"{r['template_key'].title()} record: {r['values'].get(name_key) or '?'}",
                "extracted_value": r["values"],
                "location": r["location"],
                "method": r["method"],
                "excerpt": r["excerpt"],
                "status": status,
                "extracted_at": now(),
            }
        )
    total = len(seen) + len(records)
    await db.documents.update_one(
        {"id": doc["id"]},
        {
            "$set": {
                "processing_status": "Processed",
                "extraction_status": "Extracted" if total else "No mappable fields found",
                "extraction_stats": stats,
                "injection_warnings": warnings,
                "content_preview": "\n".join(u["text"] for u in content["units"])[:4000],
            }
        },
    )
    if app:
        await refresh_status(app["id"])
    return {"fields": len(seen), "records": len(records), **stats, "injection_warnings": warnings}


async def store_document(
    program_id: str,
    app_id: str | None,
    category: str,
    filename: str,
    data: bytes,
    user: dict[str, Any],
    source: str = "upload",
    source_url: str | None = None,
) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    ver = (
        await db.documents.count_documents(
            {"program_id": program_id, "app_id": app_id, "filename": filename}
        )
        + 1
    )
    file_id = await fs.upload_from_stream(filename, data, metadata={"program_id": program_id})
    doc = {
        "id": new_id("doc_"),
        "program_id": program_id,
        "app_id": app_id,
        "category": category,
        "filename": filename,
        "file_type": filename.rsplit(".", 1)[-1].lower() if "." in filename else "",
        "size": len(data),
        "uploaded_at": now(),
        "uploaded_by": user["email"],
        "source": source,
        "source_url": source_url,
        "version": ver,
        "content_ref": str(file_id),
        "processing_status": "Uploaded",
        "extraction_status": "Pending",
    }
    await db.documents.insert_one(dict(doc))
    await audit(
        user,
        "document.upload",
        "document",
        doc["id"],
        program_id,
        {"filename": filename, "source": source},
    )
    result = await process_document(doc, data, user)
    return strip(await db.documents.find_one({"id": doc["id"]})), result


async def execute_assessment(app: dict[str, Any], user: dict[str, Any]) -> dict[str, Any]:
    await db.applications.update_one(
        {"id": app["id"]}, {"$set": {"status": "Assessment In Progress"}}
    )
    try:
        ctx = await build_context(app)
        result = run_assessment(ctx)
    except Exception as exc:
        await db.applications.update_one({"id": app["id"]}, {"$set": {"status": app["status"]}})
        raise HTTPException(500, "Assessment execution failed") from exc
    version = await db.assessment_runs.count_documents({"app_id": app["id"]}) + 1
    await db.assessment_runs.update_many(
        {"app_id": app["id"], "status": {"$ne": "Superseded"}},
        {"$set": {"status": "Superseded", "superseded_at": now()}},
    )
    disp = result["agents"]["disposition"]
    cloud = result["agents"]["cloud"]
    plat = result["agents"]["platform"]
    status = "Needs Information" if disp["primary"] == "NEEDS_INFORMATION" else "Architect Review Required"
    run = {
        "id": new_id("run_"),
        "app_id": app["id"],
        "program_id": app["program_id"],
        "version": version,
        "status": "Assessment Completed",
        "created_at": now(),
        "created_by": user["email"],
        "rule_pack_version": ctx["rule_pack_version"],
        "policy_snapshot": ctx["policy"],
        "human_decision": None,
        "override_history": [],
        "lifecycle_stage": "assessment",
        **result,
    }
    run["log"] = [{"at": now(), **entry} for entry in result["log"]]
    await db.assessment_runs.insert_one(dict(run))
    for f in result["agents"]["technical"]["findings"]:
        await db.assessment_findings.insert_one(
            {
                "id": new_id("fnd_"),
                "run_id": run["id"],
                "app_id": app["id"],
                "program_id": app["program_id"],
                **f,
            }
        )
    await db.disposition_recommendations.insert_one(
        {
            "id": new_id("dr_"),
            "run_id": run["id"],
            "app_id": app["id"],
            "program_id": app["program_id"],
            "primary": disp["primary"],
            "alternative": disp["alternative"],
            "scores": disp["scores"],
            "origin": "ai",
        }
    )
    await db.cloud_recommendations.insert_one(
        {
            "id": new_id("cr_"),
            "run_id": run["id"],
            "app_id": app["id"],
            "program_id": app["program_id"],
            "preferred": cloud["preferred"],
            "alternative": cloud["alternative"],
            "scores": {p: r["overall_score"] for p, r in cloud["providers"].items()},
        }
    )
    await db.platform_recommendations.insert_one(
        {
            "id": new_id("pr_"),
            "run_id": run["id"],
            "app_id": app["id"],
            "program_id": app["program_id"],
            "selected": plat["selected"]["service"] if plat and plat["selected"] else None,
            "alternative": plat["alternative"]["service"] if plat and plat["alternative"] else None,
        }
    )
    no_cloud = disp["primary"] in ("NEEDS_INFORMATION", "Retire", "Retain")
    await db.applications.update_one(
        {"id": app["id"]},
        {
            "$set": {
                "status": status,
                "latest_run_id": run["id"],
                "disposition": disp["primary"],
                "target_cloud": None if no_cloud else cloud["preferred"],
                "target_platform": (
                    None if no_cloud or not (plat and plat["selected"]) else plat["selected"]["service"]
                ),
                "human_disposition": None,
                "completeness_pct": result["completeness_pct"],
                "confidence": result["confidence"]["level"],
                "data_changed_since_assessment": False,
                "dependency_count": len(ctx["dependencies"]),
            }
        },
    )
    await audit(
        user,
        "assessment.run",
        "assessment_run",
        run["id"],
        app["program_id"],
        {"app_id": app["id"], "version": version, "primary": disp["primary"]},
    )
    out = strip(run)
    assert out is not None
    return out
