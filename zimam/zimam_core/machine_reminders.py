# -*- coding: utf-8 -*-
# Copyright (c) 2026, جدوى للدراسات والتطوير — منتج زِمام
# For license information, please see license.txt
"""متى يُرسل تنبيه انتهاء ضمان الآلة أو عقد صيانتها — منطق خالص بلا Frappe (اختباره tools/test_machine_reminders.py)."""

DEFAULT_DAYS_BEFORE = 30
REPEAT_EVERY_DAYS = 7


def reminder_due(end, today, days_before, sent_on=None):
	"""كل أسبوع داخل مهلة التنبيه قبل الانتهاء، ثم مرة واحدة بعد الانتهاء. التواريخ من نوع date."""
	if not end:
		return False
	remaining = (end - today).days
	if remaining < 0:
		return sent_on is None or sent_on <= end
	if remaining > (days_before or DEFAULT_DAYS_BEFORE):
		return False
	return sent_on is None or (today - sent_on).days >= REPEAT_EVERY_DAYS
