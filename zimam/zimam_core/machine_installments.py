# -*- coding: utf-8 -*-
# Copyright (c) 2026, جدوى للدراسات والتطوير — منتج زِمام
# For license information, please see license.txt
"""أقساط شراء آلة الطباعة — منطق خالص بلا Frappe (اختباره tools/test_machine_installments.py)."""


def summarize(rows):
	"""(إجمالي الأقساط، المدفوع، المتبقي) بدقة البيسة."""
	total = round(sum(float(r.get("amount") or 0) for r in rows), 3)
	paid = round(sum(float(r.get("amount") or 0) for r in rows if r.get("is_paid")), 3)
	return total, paid, round(total - paid, 3)


def over_allocated(rows, voucher_amounts):
	"""السندات التي يزيد مجموع الأقساط المربوطة بها على مبلغها: {السند: مجموع الأقساط}."""
	linked = {}
	for r in rows:
		v = r.get("payment_voucher")
		if v:
			linked[v] = linked.get(v, 0.0) + float(r.get("amount") or 0)
	return {v: round(s, 3) for v, s in linked.items() if s - float(voucher_amounts.get(v) or 0) > 0.0005}
