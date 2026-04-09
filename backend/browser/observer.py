"""DOM observer producing ObservedPage-shaped dicts (RUNTIME_CONTRACTS ObservedPage, FormField)."""

from __future__ import annotations

import hashlib
import re
from datetime import datetime, timezone
from typing import Any

from playwright.sync_api import Page


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _fid(label: str, name: str, el_id: str) -> str:
    raw = f"{label}|{name}|{el_id}".encode("utf-8")
    return f"field_{hashlib.sha256(raw).hexdigest()[:20]}"


def _field_type(tag: str, input_type: str) -> str:
    t = (input_type or "").lower()
    if tag == "textarea":
        return "textarea"
    if tag != "input":
        if tag == "select":
            return "select"
        return "unknown"
    if t in ("text", "search", ""):
        return "text"
    if t == "email":
        return "email"
    if t == "tel":
        return "phone"
    if t == "number":
        return "number"
    if t == "date":
        return "date"
    if t == "checkbox":
        return "checkbox"
    if t == "radio":
        return "radio"
    if t == "file":
        return "file"
    return "unknown"


def observe_page(page: Page, *, run_id: str, page_id: str) -> dict[str, Any]:
    url = page.url
    title = page.title()

    form_fields: list[dict[str, Any]] = []
    action_targets: list[dict[str, Any]] = []

    # Inputs and textareas
    controls = page.locator("input, textarea, select")
    for i in range(controls.count()):
        el = controls.nth(i)
        try:
            if not el.is_visible():
                continue
        except Exception:
            continue
        tag = el.evaluate("e => e.tagName.toLowerCase()")
        input_type = ""
        if tag == "input":
            input_type = el.get_attribute("type") or "text"
        name = el.get_attribute("name") or ""
        el_id = el.get_attribute("id") or ""
        aria = el.get_attribute("aria-label") or ""
        ph = el.get_attribute("placeholder") or ""
        label_text = ""
        if el_id:
            lab = page.locator(f"label[for='{el_id}']")
            if lab.count() > 0:
                try:
                    label_text = lab.first.inner_text().strip()
                except Exception:
                    pass
        if not label_text:
            label_text = aria or ph or name or el_id or "field"

        fid = _fid(label_text, name, el_id)
        req = el.get_attribute("required") is not None
        cur = None
        try:
            if tag == "input" and input_type not in ("checkbox", "radio", "file"):
                cur = el.input_value()
        except Exception:
            cur = None

        options: list[dict[str, str]] = []
        if tag == "select":
            opts = el.locator("option")
            for j in range(opts.count()):
                opt = opts.nth(j)
                try:
                    options.append({"value": opt.get_attribute("value") or "", "label": opt.inner_text().strip()})
                except Exception:
                    pass

        form_fields.append(
            {
                "field_id": fid,
                "label": label_text[:512],
                "field_type": _field_type(tag, input_type),
                "required": req,
                "visible": True,
                "current_value": cur,
                "options": options,
                "locator_hint": {
                    "by": "css",
                    "selector_hint": _css_for_element(el_id, name, label_text),
                    "tag": tag,
                    "name": name,
                    "id": el_id,
                },
                "placeholder": ph[:256] if ph else None,
                "aria_description": aria[:512] if aria else None,
            }
        )

    # Submit buttons
    btn_loc = page.locator("button[type='submit'], input[type='submit']")
    for i in range(btn_loc.count()):
        btn = btn_loc.nth(i)
        try:
            if not btn.is_visible():
                continue
        except Exception:
            continue
        txt = ""
        try:
            txt = btn.inner_text().strip()
        except Exception:
            pass
        bid = hashlib.sha256(f"btn|{txt}|{len(action_targets)}".encode()).hexdigest()[:16]
        action_targets.append(
            {
                "target_id": f"btn_{bid}",
                "kind": "submit",
                "label": txt[:256],
                "locator_hint": {"by": "text", "text": txt} if txt else {"by": "role", "role": "button"},
            }
        )

    fp = _page_fingerprint(form_fields, action_targets, url)
    validation_messages: list[dict[str, str]] = []
    err_loc = page.locator(".error, .invalid-feedback, [role='alert']")
    for i in range(min(err_loc.count(), 20)):
        err = err_loc.nth(i)
        try:
            if err.is_visible():
                validation_messages.append({"text": err.inner_text().strip()[:512]})
        except Exception:
            pass

    return {
        "page_id": page_id,
        "run_id": run_id,
        "url": url,
        "title": title[:1024],
        "visible_sections": [{"section_key": "main", "title": title[:256]}],
        "form_fields": form_fields,
        "action_targets": action_targets,
        "validation_messages": validation_messages,
        "page_fingerprint": fp,
        "captured_at": _utcnow_iso(),
    }


def _css_for_element(el_id: str, name: str, label: str) -> str:
    if el_id:
        return f"#{_escape_id(el_id)}"
    if name:
        return f"[name='{_escape_attr(name)}']"
    return f"getByLabel({label[:40]!r})"


def _escape_id(s: str) -> str:
    return re.sub(r"([.#:[\\],])", r"\\\1", s)


def _escape_attr(s: str) -> str:
    return s.replace("'", "\\'")


def _page_fingerprint(
    fields: list[dict[str, Any]],
    actions: list[dict[str, Any]],
    url: str,
) -> str:
    parts = [url]
    for f in sorted(fields, key=lambda x: x["field_id"]):
        parts.append(f"{f['field_id']}:{f['field_type']}:{f['label'][:64]}")
    for a in actions:
        parts.append(f"{a.get('target_id')}:{a.get('kind')}")
    raw = "\n".join(parts).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()
