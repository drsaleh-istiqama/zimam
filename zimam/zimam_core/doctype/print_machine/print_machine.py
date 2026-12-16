# -*- coding: utf-8 -*-
# Copyright (c) 2026, جدوى للدراسات والتطوير — منتج زِمام
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, getdate, nowdate

from zimam.utils import notify_roles
from zimam.zimam_core.machine_reminders import reminder_due

# (تاريخ البدء، تاريخ الانتهاء، حقل آخر تنبيه، التسمية، جهة التقديم)
COVERAGE = (
	("warranty_start", "warranty_end", "warranty_reminder_sent_on", "ضمان", "warranty_provider"),
	("maintenance_start", "maintenance_end", "maintenance_reminder_sent_on", "عقد صيانة", "maintenance_provider"),
)


class PrintMachine(Document):
	def validate(self):
		before = self.get_doc_before_save()
		for start, end, sent_on, label, _provider in COVERAGE:
			if self.get(start) and self.get(end) and getdate(self.get(end)) < getdate(self.get(start)):
				frappe.throw(_("تاريخ انتهاء {0} لا يسبق تاريخ بدئه").format(_(label)))
			# تجديد الضمان أو العقد يعيد دورة التنبيه من أولها
			if before and str(before.get(end) or "") != str(self.get(end) or ""):
				self.set(sent_on, None)


def send_expiry_reminders():
	"""مهمة يومية: تنبيه المسؤول عن المتابعة ومدير الذراع ومدير المؤسسة قبل انتهاء الضمان أو عقد الصيانة."""
	today = getdate(nowdate())
	fields = ["name", "responsible", "expiry_reminder_days"]
	for _start, end, sent_on, _label, provider in COVERAGE:
		fields += [end, sent_on, provider]
	for m in frappe.get_all("Print Machine", filters={"is_active": 1}, fields=fields):
		for _start, end, sent_on, label, provider in COVERAGE:
			if not m.get(end):
				continue
			end_date = getdate(m.get(end))
			last = getdate(m.get(sent_on)) if m.get(sent_on) else None
			if not reminder_due(end_date, today, cint(m.expiry_reminder_days), last):
				continue
			_notify(m, _(label), end_date, (end_date - today).days, m.get(provider))
			frappe.db.set_value("Print Machine", m.name, sent_on, today, update_modified=False)


def _notify(m, label, end_date, remaining, provider):
	if remaining < 0:
		subject = _("انتهى {0} الآلة «{1}»").format(label, m.name)
	else:
		subject = _("تنبيه: {0} الآلة «{1}» ينتهي خلال {2} يومًا").format(label, m.name, remaining)
	message = _("{0} الآلة «{1}» — تاريخ الانتهاء {2} — الجهة: {3}. راجع التجديد.").format(
		label, m.name, frappe.format(end_date, "Date"), provider or "-")
	# تعذّر البريد (مثلًا بلا حساب صادر) لا يوقف بقية التنبيهات؛ الإشعار الداخلي يُسجَّل قبل محاولة البريد
	try:
		recipients = notify_roles(["مدير المؤسسة", "مدير ذراع"], subject, message, "Print Machine", m.name)
		if m.responsible and m.responsible not in recipients:
			frappe.get_doc({"doctype": "Notification Log", "for_user": m.responsible, "type": "Alert", "subject": subject,
				"email_content": message, "document_type": "Print Machine", "document_name": m.name}).insert(ignore_permissions=True)
			frappe.sendmail(recipients=[m.responsible], subject=subject, message=message,
				reference_doctype="Print Machine", reference_name=m.name, now=False)
	except Exception:
		frappe.log_error(title="تنبيه انتهاء ضمان/صيانة آلة طباعة")
