# -*- coding: utf-8 -*-
# Copyright (c) 2026, جدوى للدراسات والتطوير — منتج زِمام
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt, getdate, nowdate

from zimam.utils import notify_roles
from zimam.zimam_core.machine_installments import over_allocated, summarize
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
		self.validate_installments()

	def validate_installments(self):
		"""سند الصرف المربوط هو مرجع «مدفوع»: يُحتسب القسط مدفوعًا حين يُسجَّل دفع سنده لا بعلامة يدوية."""
		amounts = {}
		for row in self.get("installments") or []:
			if flt(row.amount) <= 0:
				frappe.throw(_("القسط في السطر {0}: المبلغ يجب أن يكون أكبر من صفر").format(row.idx))
			if not row.payment_voucher:
				continue
			v = frappe.db.get_value("Payment Voucher", row.payment_voucher,
				["amount", "print_machine", "workflow_state", "paid_on", "docstatus"], as_dict=True)
			if not v or v.docstatus == 2:
				frappe.throw(_("القسط في السطر {0}: سند الصرف {1} ملغى أو غير موجود").format(row.idx, row.payment_voucher))
			if v.print_machine != self.name:
				frappe.throw(_("القسط في السطر {0}: اختر هذه الآلة في سند الصرف {1} أولًا").format(row.idx, row.payment_voucher))
			amounts[row.payment_voucher] = v.amount
			row.is_paid = 1 if v.workflow_state == "مدفوع" else 0
			row.paid_on = v.paid_on if row.is_paid else None
		rows = [r.as_dict() for r in self.get("installments") or []]
		for voucher, linked in over_allocated(rows, amounts).items():
			frappe.throw(_("الأقساط المربوطة بالسند {0} مجموعها {1} ويزيد على مبلغه").format(voucher, linked))
		self.installments_total, self.installments_paid, self.installments_remaining = summarize(rows)


def check_voucher_machine(voucher):
	"""لا يُغيَّر في السند ما يناقض أقساطًا مربوطة به: لا آلة أخرى ولا مبلغ أقل من مجموعها."""
	rows = frappe.get_all("Machine Installment", filters={"payment_voucher": voucher.name, "parenttype": "Print Machine"}, fields=["parent", "amount"])
	for r in rows:
		if r.parent != voucher.print_machine:
			frappe.throw(_("السند مربوط بأقساط الآلة «{0}»؛ أزل الربط من جدول أقساطها أولًا").format(r.parent))
	if over_allocated([{"payment_voucher": voucher.name, "amount": r.amount} for r in rows], {voucher.name: voucher.amount}):
		frappe.throw(_("مبلغ السند أقل من مجموع الأقساط المربوطة به"))


def sync_installments(voucher):
	"""يُستدعى عند دفع سند الصرف أو إلغائه: يحدّث أقساطه ومجاميع آلاتها دون إعادة حفظ الآلة (فلا يتعطّل الدفع بحقل ناقص فيها)."""
	rows = frappe.get_all("Machine Installment", filters={"payment_voucher": voucher.name, "parenttype": "Print Machine"}, fields=["name", "parent"])
	if not rows:
		return
	cancelled = voucher.docstatus == 2
	paid = voucher.docstatus == 1 and voucher.workflow_state == "مدفوع"
	for r in rows:
		values = {"is_paid": 1 if paid else 0, "paid_on": (voucher.paid_on or nowdate()) if paid else None}
		if cancelled:
			values["payment_voucher"] = None  # يبقى القسط مستحقًا ويمكن ربطه بالسند البديل
		frappe.db.set_value("Machine Installment", r.name, values)
	for machine in {r.parent for r in rows}:
		total, done, remaining = summarize(frappe.get_all("Machine Installment",
			filters={"parent": machine, "parenttype": "Print Machine"}, fields=["amount", "is_paid"]))
		frappe.db.set_value("Print Machine", machine, {"installments_total": total, "installments_paid": done, "installments_remaining": remaining})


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
