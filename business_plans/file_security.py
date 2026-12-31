"""Business-scoped private File validation shared by validation and funding."""

import frappe


def _file_by_url(url):
    name = frappe.db.get_value("File", {"file_url": url}, "name")
    if not name:
        frappe.throw("The selected file record could not be found", frappe.PermissionError)
    return frappe.get_doc("File", name)


def claim_private_file(url, doctype, name):
    if not url:
        return None
    file_doc = _file_by_url(url)
    file_doc.check_permission("read")
    if file_doc.owner != frappe.session.user and file_doc.attached_to_name != name:
        frappe.throw("Choose a file you own or can access as an authorized business member", frappe.PermissionError)
    if file_doc.attached_to_name and (file_doc.attached_to_doctype != doctype or file_doc.attached_to_name != name):
        frappe.throw("This file is already attached to another record. Upload a separate private copy.", frappe.PermissionError)
    file_doc.is_private = 1
    file_doc.attached_to_doctype = doctype
    file_doc.attached_to_name = name
    file_doc.save(ignore_permissions=True)
    file_doc.reload()
    if not file_doc.is_private or file_doc.attached_to_doctype != doctype or file_doc.attached_to_name != name:
        frappe.throw("The file could not be secured as a private business attachment", frappe.PermissionError)
    return file_doc


def attached_private_file(url, doctype, name):
    file_doc = _file_by_url(url)
    file_doc.check_permission("read")
    if not file_doc.is_private or file_doc.attached_to_doctype != doctype or file_doc.attached_to_name != name:
        frappe.throw("Selected files must be private and attached to this evidence record", frappe.PermissionError)
    return file_doc
