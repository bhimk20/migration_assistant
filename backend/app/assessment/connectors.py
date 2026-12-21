"""Server-side SharePoint (Microsoft Graph) and Confluence REST adapters. Read-only operations only.
A private-network gateway transport can replace `_client()` for restricted corporate environments."""
import base64
from urllib.parse import urlparse, quote
import httpx

TIMEOUT = 20

SHAREPOINT_FIELDS = ["site_url", "site_id", "library", "folder_path", "tenant_id", "client_id"]
CONFLUENCE_FIELDS = ["base_url", "deployment", "space_key", "page_url", "page_id", "username"]
REQUIRED = {"sharepoint": ["site_url", "tenant_id", "client_id"], "confluence": ["base_url", "deployment", "space_key"]}
PERMISSION_NOTES = {
    "sharepoint": "Entra ID app registration (client credentials) with Microsoft Graph application permission Sites.Selected (read) granted to the selected site only. Secret: client secret.",
    "confluence": "Cloud: Atlassian account email + API token with read access to the space. Data Center: Personal Access Token with read permission. Secret: API token / PAT.",
}


class ConnectorError(Exception):
    pass


def _client():
    return httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=True)


async def _check(resp, what):
    if resp.status_code >= 400:
        raise ConnectorError(f"{what} failed: HTTP {resp.status_code} {resp.text[:200]}")
    return resp


# ---------------- SharePoint ----------------
async def _sp_token(cfg, secret):
    async with _client() as c:
        r = await c.post(f"https://login.microsoftonline.com/{cfg['tenant_id']}/oauth2/v2.0/token", data={
            "client_id": cfg["client_id"], "client_secret": secret, "grant_type": "client_credentials",
            "scope": "https://graph.microsoft.com/.default"})
        await _check(r, "Entra ID token request")
        return r.json()["access_token"]


async def _sp_site(c, cfg, h):
    if cfg.get("site_id"):
        r = await c.get(f"https://graph.microsoft.com/v1.0/sites/{cfg['site_id']}", headers=h)
    else:
        u = urlparse(cfg["site_url"])
        r = await c.get(f"https://graph.microsoft.com/v1.0/sites/{u.hostname}:{u.path.rstrip('/') or '/'}", headers=h)
    await _check(r, "Site lookup")
    return r.json()


async def _sp_drive(c, site, cfg, h):
    r = await _check(await c.get(f"https://graph.microsoft.com/v1.0/sites/{site['id']}/drives", headers=h), "Library lookup")
    drives = r.json().get("value", [])
    lib = (cfg.get("library") or "").lower()
    drive = next((d for d in drives if d["name"].lower() == lib), drives[0] if drives else None)
    if not drive:
        raise ConnectorError("No document library found on site")
    return drive


async def sharepoint_test(cfg, secret):
    token = await _sp_token(cfg, secret)
    h = {"Authorization": f"Bearer {token}"}
    async with _client() as c:
        site = await _sp_site(c, cfg, h)
        drive = await _sp_drive(c, site, cfg, h)
    return {"site": site.get("displayName"), "site_id": site["id"], "library": drive["name"]}


async def sharepoint_browse(cfg, secret, item_id=None):
    token = await _sp_token(cfg, secret)
    h = {"Authorization": f"Bearer {token}"}
    async with _client() as c:
        site = await _sp_site(c, cfg, h)
        drive = await _sp_drive(c, site, cfg, h)
        base = f"https://graph.microsoft.com/v1.0/drives/{drive['id']}"
        if item_id:
            url = f"{base}/items/{item_id}/children"
        elif cfg.get("folder_path"):
            url = f"{base}/root:/{quote(cfg['folder_path'].strip('/'))}:/children"
        else:
            url = f"{base}/root/children"
        r = await _check(await c.get(url, headers=h), "List items")
        items = [{"id": i["id"], "name": i["name"], "kind": "folder" if "folder" in i else "file",
                  "size": i.get("size"), "modified": i.get("lastModifiedDateTime")} for i in r.json().get("value", [])]
        if not item_id:
            pr = await c.get(f"https://graph.microsoft.com/v1.0/sites/{site['id']}/pages", headers=h)
            if pr.status_code < 400:
                items += [{"id": f"page:{p['id']}", "name": f"{p.get('title') or p.get('name')}.html", "kind": "page"} for p in pr.json().get("value", [])]
    return items


async def sharepoint_download(cfg, secret, item_id):
    token = await _sp_token(cfg, secret)
    h = {"Authorization": f"Bearer {token}"}
    async with _client() as c:
        site = await _sp_site(c, cfg, h)
        if item_id.startswith("page:"):
            r = await _check(await c.get(f"https://graph.microsoft.com/v1.0/sites/{site['id']}/pages/{item_id[5:]}/microsoft.graph.sitePage?$expand=canvasLayout", headers=h), "Page fetch")
            p = r.json()
            html = "".join(w.get("innerHtml", "") for s in (p.get("canvasLayout") or {}).get("horizontalSections", [])
                           for col in s.get("columns", []) for w in col.get("webparts", []))
            return f"{p.get('title', 'page')}.html", f"<h1>{p.get('title', '')}</h1>{html}".encode(), p.get("webUrl")
        drive = await _sp_drive(c, site, cfg, h)
        meta = await _check(await c.get(f"https://graph.microsoft.com/v1.0/drives/{drive['id']}/items/{item_id}", headers=h), "Item metadata")
        data = await _check(await c.get(f"https://graph.microsoft.com/v1.0/drives/{drive['id']}/items/{item_id}/content", headers=h), "Download")
        return meta.json()["name"], data.content, meta.json().get("webUrl")


# ---------------- Confluence ----------------
def _cf_headers(cfg, secret):
    if cfg.get("deployment") == "datacenter":
        return {"Authorization": f"Bearer {secret}", "Accept": "application/json"}
    tok = base64.b64encode(f"{cfg.get('username', '')}:{secret}".encode()).decode()
    return {"Authorization": f"Basic {tok}", "Accept": "application/json"}


def _cf_base(cfg):
    return cfg["base_url"].rstrip("/")


async def confluence_test(cfg, secret):
    async with _client() as c:
        r = await _check(await c.get(f"{_cf_base(cfg)}/rest/api/space/{cfg['space_key']}", headers=_cf_headers(cfg, secret)), "Space lookup")
    return {"space": r.json().get("name"), "space_key": cfg["space_key"]}


async def confluence_browse(cfg, secret, item_id=None):
    h, base = _cf_headers(cfg, secret), _cf_base(cfg)
    async with _client() as c:
        if item_id:
            pages = await _check(await c.get(f"{base}/rest/api/content/{item_id}/child/page?limit=50", headers=h), "Child pages")
            atts = await _check(await c.get(f"{base}/rest/api/content/{item_id}/child/attachment?limit=50", headers=h), "Attachments")
            return [{"id": p["id"], "name": p["title"], "kind": "page"} for p in pages.json().get("results", [])] + \
                   [{"id": f"att:{item_id}:{a['id']}", "name": a["title"], "kind": "file"} for a in atts.json().get("results", [])]
        root = cfg.get("page_id")
        if root:
            return [{"id": root, "name": f"Configured page {root}", "kind": "page"}] + await confluence_browse(cfg, secret, root)
        r = await _check(await c.get(f"{base}/rest/api/content?spaceKey={cfg['space_key']}&type=page&limit=50", headers=h), "List pages")
        return [{"id": p["id"], "name": p["title"], "kind": "page"} for p in r.json().get("results", [])]


async def confluence_download(cfg, secret, item_id):
    h, base = _cf_headers(cfg, secret), _cf_base(cfg)
    async with _client() as c:
        if item_id.startswith("att:"):
            _, page_id, att_id = item_id.split(":", 2)
            r = await _check(await c.get(f"{base}/rest/api/content/{page_id}/child/attachment?limit=100", headers=h), "Attachments")
            att = next((a for a in r.json().get("results", []) if a["id"] == att_id), None)
            if not att:
                raise ConnectorError("Attachment not found")
            data = await _check(await c.get(f"{base}{att['_links']['download']}", headers=h), "Attachment download")
            return att["title"], data.content, f"{base}{att['_links'].get('webui', '')}"
        r = await _check(await c.get(f"{base}/rest/api/content/{item_id}?expand=body.storage,version", headers=h), "Page fetch")
        p = r.json()
        return f"{p['title']}.html", f"<h1>{p['title']}</h1>{p['body']['storage']['value']}".encode(), f"{base}{p.get('_links', {}).get('webui', '')}"


ADAPTERS = {
    "sharepoint": {"test": sharepoint_test, "browse": sharepoint_browse, "download": sharepoint_download, "fields": SHAREPOINT_FIELDS},
    "confluence": {"test": confluence_test, "browse": confluence_browse, "download": confluence_download, "fields": CONFLUENCE_FIELDS},
}
