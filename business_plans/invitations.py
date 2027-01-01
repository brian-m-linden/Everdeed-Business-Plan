"""Private, owner-controlled invitations to a Planning Business."""

import hashlib
import re
import secrets
from urllib.parse import quote

import frappe
from frappe.utils import add_days, escape_html, get_url, now_datetime, today

DOCTYPE = "Business Plan Invitation"
ROLES = ("Planner", "Approver", "Reviewer", "Reader")


def _digest(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _invitation(token, update_expired=True):
    if not isinstance(token, str) or not 40 <= len(token) <= 100:
        frappe.throw("This invitation link is invalid or has expired.")
    name = frappe.db.get_value(DOCTYPE, {"token_hash": _digest(token)}, "name")
    if not name:
        frappe.throw("This invitation link is invalid or has expired.")
    doc = frappe.get_doc(DOCTYPE, name)
    if doc.status != "Pending":
        frappe.throw("This invitation is no longer active.")
    if str(doc.expires_on) < today():
        if update_expired:
            frappe.db.set_value(DOCTYPE, doc.name, "status", "Expired")
        frappe.throw("This invitation has expired. Ask the business owner to send a new one.")
    return doc


def _business_title(business_id):
    plan_id = frappe.db.get_value("Planning Business", business_id, "plan_id")
    return (
        frappe.db.get_value("Business Plan", plan_id, "business_name")
        or frappe.db.get_value("Business Plan", plan_id, "plan_title")
        or business_id
    )


def list_for_business(business_id):
    rows = frappe.get_all(
        DOCTYPE,
        filters={"business_id": business_id},
        fields=["name", "invitee_email", "responsibility", "status", "invited_on", "expires_on"],
        order_by="creation desc",
    )
    for row in rows:
        row["email"] = row.pop("invitee_email")
    return rows


def has_permission(doc, user=None, ptype=None, **kwargs):
    user = user or frappe.session.user
    if user == "Administrator":
        return True
    if not doc:
        return False
    return frappe.db.get_value("Planning Business", doc.business_id, "principal") == user and ptype == "read"


def get_permission_query_conditions(user=None):
    user = frappe.db.escape(user or frappe.session.user)
    return (
        "`tabBusiness Plan Invitation`.`business_id` in "
        f"(select `name` from `tabPlanning Business` where `principal`={user})"
    )


def invite(business_id, email, responsibility):
    from .planning import access

    business = access(business_id, ["Owner"], lock=True)
    address = str(email or "").strip().casefold()
    if len(address) > 140 or not re.fullmatch(r"[^\s@<>]+@[^\s@<>]+\.[^\s@<>]+", address):
        frappe.throw("Enter a valid email address.")
    if responsibility not in ROLES:
        frappe.throw("Choose a business role for this person.")
    existing_user = frappe.db.get_value("User", {"email": address}, "name")
    member_accounts = {business.principal}
    member_accounts.update(row.account for row in business.members)
    if existing_user and existing_user in member_accounts:
        frappe.throw("That person already has access to this business.")
    for row in frappe.get_all(
        DOCTYPE,
        filters={"business_id": business.name, "status": "Pending"},
        fields=["name", "invitee_email", "expires_on"],
    ):
        if str(row.invitee_email).casefold() == address:
            if str(row.expires_on) >= today():
                frappe.throw("There is already an active invitation for that email.")
            frappe.db.set_value(DOCTYPE, row.name, "status", "Expired")

    token = secrets.token_urlsafe(36)
    doc = frappe.get_doc(
        {
            "doctype": DOCTYPE,
            "business_id": business.name,
            "invitee_email": address,
            "responsibility": responsibility,
            "status": "Pending",
            "invited_by": frappe.session.user,
            "invited_on": now_datetime(),
            "expires_on": add_days(today(), 14),
            "token_hash": _digest(token),
        }
    ).insert(ignore_permissions=True)
    url = get_url("/business_plans_invitation?token=" + quote(token, safe=""))
    inviter = frappe.db.get_value("User", frappe.session.user, "full_name") or frappe.session.user
    title = _business_title(business.name)
    message = (
        f"<p>{escape_html(inviter)} invited you to contribute to "
        f"<strong>{escape_html(title)}</strong> in EverDeed Business Plans.</p>"
        f"<p>Your business role will be <strong>{escape_html(responsibility)}</strong>. "
        "You will need to sign in with this email address to accept the invitation.</p>"
        f'<p><a href="{escape_html(url)}">Review invitation</a></p>'
        "<p>This invitation expires in 14 days. If you were not expecting it, you can ignore this email.</p>"
    )
    frappe.sendmail(
        recipients=[address],
        subject=f"Invitation to contribute to {title}",
        message=message,
        reference_doctype=DOCTYPE,
        reference_name=doc.name,
    )
    return {"name": doc.name, "email": address, "responsibility": responsibility, "status": "Pending"}


@frappe.whitelist(allow_guest=True)
def invitation_details(token):
    doc = _invitation(token)
    return {
        "business": _business_title(doc.business_id),
        "email": doc.invitee_email,
        "role": doc.responsibility,
        "expires_on": str(doc.expires_on),
        "inviter": frappe.db.get_value("User", doc.invited_by, "full_name") or doc.invited_by,
        "already_signed_in": frappe.session.user != "Guest",
    }


@frappe.whitelist(methods=["POST"])
def accept_invitation(token):
    if frappe.session.user == "Guest":
        frappe.throw("Sign in with the invited email address to accept this invitation.", frappe.PermissionError)
    doc = _invitation(token)
    user_email = frappe.db.get_value("User", frappe.session.user, "email") or frappe.session.user
    if str(user_email).strip().casefold() != doc.invitee_email.casefold():
        frappe.throw("This invitation was sent to a different email address. Sign in with the invited account.", frappe.PermissionError)

    # Use the same lock order as cancellation (business, then invitation) so an
    # acceptance and a cancellation cannot both succeed from stale reads.
    business = frappe.get_doc("Planning Business", doc.business_id, for_update=True)
    doc.reload()
    if doc.status != "Pending":
        frappe.throw("This invitation is no longer active.")
    if str(doc.expires_on) < today():
        doc.status = "Expired"
        doc.save(ignore_permissions=True)
        frappe.throw("This invitation has expired. Ask the business owner to send a new one.")
    if str(user_email).strip().casefold() != doc.invitee_email.casefold():
        frappe.throw("This invitation was sent to a different email address. Sign in with the invited account.", frappe.PermissionError)

    user_doc = frappe.get_doc("User", frappe.session.user)
    if not frappe.db.exists("Role", "Planning User"):
        frappe.throw("The Business Plans access role is missing. Ask the site administrator to run the app migration, then try again.")
    user_changed = user_doc.user_type != "System User"
    if user_doc.user_type != "System User":
        user_doc.user_type = "System User"
    if not any(row.role == "Planning User" for row in user_doc.roles):
        user_doc.append("roles", {"role": "Planning User"})
        user_changed = True
    if user_changed:
        user_doc.save(ignore_permissions=True)
    if frappe.session.user == business.principal or any(row.account == frappe.session.user for row in business.members):
        doc.status = "Accepted"
        doc.accepted_by = frappe.session.user
        doc.accepted_on = now_datetime()
        doc.save(ignore_permissions=True)
        return {"business_id": business.name, "business": _business_title(business.name)}
    business.append("members", {"account": frappe.session.user, "responsibility": doc.responsibility})
    business.save(ignore_permissions=True)
    doc.status = "Accepted"
    doc.accepted_by = frappe.session.user
    doc.accepted_on = now_datetime()
    doc.save(ignore_permissions=True)
    return {"business_id": business.name, "business": _business_title(business.name)}


@frappe.whitelist(methods=["POST"])
def cancel_invitation(business_id, invitation_id):
    from .planning import access

    business = access(business_id, ["Owner"], lock=True)
    doc = frappe.get_doc(DOCTYPE, invitation_id)
    if doc.business_id != business.name:
        frappe.throw("Invitation does not belong to this business.", frappe.PermissionError)
    if doc.status != "Pending":
        frappe.throw("Only pending invitations can be cancelled.")
    doc.status = "Cancelled"
    doc.save(ignore_permissions=True)
    return {"name": doc.name, "status": doc.status}
