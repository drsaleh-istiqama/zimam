# -*- coding: utf-8 -*-
# Copyright (c) 2026, جدوى للدراسات والتطوير — منتج زِمام
"""هوية المؤسسة داخل سطح المكتب (0.19.0) — بقرار د. صالح 2026-12-01.

«زِمام» يظهر عند فتح النظام (شاشة الدخول والتحميل) وفي سطر «يعمل هذا النظام من خلال منصة زِمام»؛
وبعد الدخول يظهر اسم المؤسسة وشعارها. تُفعَّل فقط لملف تعريف يحوي مفتاح `brand`:

    "brand": {"name": "…", "logo": "<الشعار الكامل>.png", "mark": "<الشارة المربعة>.png"}

الصور في public/images/brands/. التبديل في بيانات الإقلاع وقت التشغيل: لا يعدّل مساحة العمل المخزَّنة ولا الأسماء المعرِّفة
(name/title/route)، فلا يتأثر التوجيه، ويُلغى بحذف المفتاح.
"""
import json
import os

PLATFORM = "زِمام"
PLATFORM_PHRASE = "منصة " + PLATFORM  # سطر الانتماء يبقى كما هو
ASSETS = "/assets/zimam/images/brands/"
TEXT_KEYS = ("label", "text", "title", "app_title")  # مفاتيح العرض فقط
BOOT_KEYS = ("workspaces", "allowed_workspaces", "module_sidebars", "workspace_sidebar_item", "app_data", "apps_data", "dock")


def load_brand(profile_name):
	"""قسم brand من ملف التعريف، أو None. الاسم غير الصالح للملف يُهمل."""
	if not profile_name or not str(profile_name).replace("-", "").replace("_", "").isalnum():
		return None
	path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "profiles", "%s.json" % profile_name)
	if not os.path.exists(path):
		return None
	with open(path, encoding="utf-8") as fh:
		brand = json.load(fh).get("brand")
	if not brand or not brand.get("name"):
		return None
	out = {"name": brand["name"]}
	for key in ("logo", "mark"):
		out[key] = ASSETS + brand[key] if brand.get(key) else ""
	return out


def rename(value, name):
	if not isinstance(value, str) or PLATFORM not in value or PLATFORM_PHRASE in value:
		return value
	return value.replace(PLATFORM, name)


def _walk(node, name):
	"""نسخة معدَّلة من العقدة (لا تعديل في المكان: قد تكون من ذاكرة الخادم المؤقتة)."""
	if isinstance(node, dict):
		out = node.copy()
		for key, val in node.items():
			if isinstance(val, str):
				if key in TEXT_KEYS:
					out[key] = rename(val, name)
			else:
				out[key] = _walk(val, name)
		return out
	if isinstance(node, list):
		return [_walk(item, name) for item in node]
	return node


def apply_to_boot(bootinfo, brand):
	"""يبدّل نصوص العرض والترجمات والشعار في bootinfo. آمن للتكرار."""
	name = brand["name"]
	messages = bootinfo.get("__messages")
	if messages:
		bootinfo["__messages"] = {key: rename(val, name) for key, val in messages.items()}
	for key in BOOT_KEYS:
		if bootinfo.get(key):
			bootinfo[key] = _walk(bootinfo.get(key), name)
	mark = brand.get("mark")
	if mark:
		bootinfo["app_logo_url"] = mark
		for app in (bootinfo.get("app_data") or []):  # نُسخ منسوخة أعلاه
			if app.get("app_name") == "zimam":
				app["app_logo_url"] = mark
		for app in ((bootinfo.get("apps_data") or {}).get("apps") or []):
			if app.get("name") == "zimam":
				app["logo"] = mark
	zimam = dict(bootinfo.get("zimam") or {})
	zimam["brand"] = brand
	bootinfo["zimam"] = zimam


def extend_bootinfo(bootinfo):
	"""خطاف extend_bootinfo: يعمل في كل طلب (مع الذاكرة المؤقتة أو دونها) وبعد ضبط الشعار الافتراضي."""
	import frappe

	try:
		brand = load_brand(frappe.db.get_single_value("Zimam Settings", "institution_profile"))
		if brand:
			apply_to_boot(bootinfo, brand)
	except Exception:
		frappe.log_error(title="zimam: brand failed")
