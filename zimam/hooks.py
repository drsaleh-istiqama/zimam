# -*- coding: utf-8 -*-
app_name = "zimam"
app_title = "زِمام"
app_publisher = "جدوى للدراسات والتطوير"
app_description = "زِمام — نظام إدارة المؤسسات المالي والإداري فوق ERPNext: الأذرع الاستثمارية، العطاء الوقفي، الخدمات، الفعاليات، الشؤون القانونية، والحزم القطاعية (التراثية والخيرية)"
app_email = "info@jadwa.om"
app_license = "MIT"

# التطبيقات المطلوبة (صيغة Frappe Cloud / v15+)
required_apps = ["frappe/erpnext"]

# الظهور في شاشة التطبيقات وسطح المكتب (v15/v16)
app_logo_url = "/assets/zimam/images/zimam-mark.png"
app_home = "/desk/zimam"  # v16: مسار سطح المكتب /desk (يُعاد توجيه /app إليه)
add_to_apps_screen = [
	{
		"name": "zimam",
		"logo": "/assets/zimam/images/zimam-mark.png",
		"title": "زِمام",
		"route": "/desk/zimam",
	}
]

# ---------------------------------------------------------------------------
# التثبيت والترحيل — دوال آمنة للتكرار
# ---------------------------------------------------------------------------
after_install = "zimam.setup.install.after_install"
after_migrate = "zimam.setup.install.after_migrate"

# ---------------------------------------------------------------------------
# أحداث مستندات ERPNext القياسية
# ---------------------------------------------------------------------------
doctype_js = {
	"User": "public/js/user_zimam.js",  # زر «تخصيص حزمة زِمام» في شاشة المستخدم
	"Payment Entry": "public/js/payment_entry_zimam.js",  # سند القبض: الصندوق وزر الطباعة (0.14.0)
	"Sales Invoice": "public/js/sales_invoice_zimam.js",  # زر طباعة الفاتورة بالنموذج العربي (0.14.0)
}

jinja = {"methods": ["zimam.utils.hijri_str", "zimam.utils.quote_asset"]}

doc_events = {
	"Employee": {
		"validate": "zimam.integrations.hr_identity.employee_validate",
		"on_update": "zimam.integrations.hr_archive.employee_on_update",
		"on_trash": "zimam.integrations.hr_archive.employee_on_trash",
	},
	"Payment Entry": {
		"before_validate": "zimam.integrations.receipts.payment_entry_before_validate",
		"after_insert": "zimam.integrations.finance_notices.payment_entry_after_insert",
		"on_submit": ["zimam.integrations.finance_notices.payment_entry_on_submit", "zimam.setup.print_layer.attach_pdf"],
	},
	"Sales Invoice": {
		"on_submit": ["zimam.integrations.selling.sales_invoice_on_submit", "zimam.integrations.finance_notices.sales_invoice_on_submit", "zimam.setup.print_layer.attach_pdf"],
		"on_cancel": "zimam.integrations.selling.sales_invoice_on_cancel",
	},
	"Quotation": {
		"on_submit": ["zimam.integrations.selling.quotation_on_submit", "zimam.setup.print_layer.attach_pdf"],
		"on_update_after_submit": "zimam.integrations.selling.quotation_on_update_after_submit",
		"on_cancel": "zimam.integrations.selling.quotation_on_cancel",
	},
	"Sales Order": {
		"on_submit": "zimam.integrations.selling.sales_order_on_submit",
	},
}

# ---------------------------------------------------------------------------
# المهام المجدولة
# ---------------------------------------------------------------------------
scheduler_events = {
	"daily": [
		"zimam.zimam_core.doctype.legal_matter.legal_matter.send_expiry_reminders",
		"zimam.zimam_heritage.doctype.cabinet_intake.cabinet_intake.send_return_due_reminders",
		# الحزمة الخيرية: استحقاقات الكفالات تُقيَّد يوم حلولها لا قبله (أو قبلها بأيام محددة في الإعدادات)
		"zimam.zimam_charity.doctype.sponsorship.sponsorship.generate_dues",
		# المطبعة: عروض الأسعار المُرسلة التي تجاوزت «صالح حتى» تصير منتهية الصلاحية
		"zimam.zimam_core.doctype.print_estimate.print_estimate.expire_estimates",
		# آلات الطباعة: تنبيه قبل انتهاء الضمان أو عقد الصيانة
		"zimam.zimam_core.doctype.print_machine.print_machine.send_expiry_reminders",
		# التحصيل: ملخص يومي واحد بالفواتير المتأخرة ووعود السداد الحالّة (يُعطَّل من إعدادات زِمام)
		"zimam.zimam_core.doctype.collection_followup.collection_followup.send_overdue_reminders",
		# الإشعارات المالية: استحقاق قريب + صناديق نزل رصيدها عن حدّها (ملخص واحد لكل نوع)
		"zimam.integrations.finance_notices.send_finance_alerts",
	],
}

# ---------------------------------------------------------------------------
# العلامة: «يعمل هذا النظام من خلال منصة زِمام» — كل مؤسسة تبقي اسمها وشعارها
# ---------------------------------------------------------------------------
from zimam import __version__ as _v  # noqa: E402

app_include_js = [f"/assets/zimam/js/zimam_branding.js?v={_v}", f"/assets/zimam/js/zimam_scan.js?v={_v}"]  # رقم الإصدار يمنع المتصفح من خدمة نسخة قديمة بعد النشر
app_include_css = [f"/assets/zimam/css/zimam-desk.css?v={_v}"]
web_include_css = ["/assets/zimam/css/zimam-web.css"]

# الصفحة الرسمية (صفحة الهبوط) وشاشة الدخول
home_page = "login"  # الواجهة الرسمية = شاشة الدخول فقط (بقرار د. صالح 2026-09-20)؛ صفحة التعريف تبقى على /zimam-home
boot_session = "zimam.setup.boot.boot_session"
# اسم المؤسسة وشعارها بعد الدخول (ملفات التعريف التي تحوي brand)؛ شاشة الدخول والتحميل تبقى لزِمام (0.19.0)
extend_bootinfo = ["zimam.setup.brand.extend_bootinfo"]
# بعد الدخول: مساحة زِمام مباشرة (لا شاشة أيقونات سطح المكتب) — بقرار د. صالح 2026-09-21
on_session_creation = "zimam.setup.boot.on_session_creation"
website_context = {"footer_powered": "يعمل هذا الموقع من خلال منصة زِمام", "splash_image": "/assets/zimam/images/zimam-logo.png"}
update_website_context = ["zimam.setup.boot.website_context"]

# لا نعدّل نواة ERPNext إطلاقًا؛ الحقول الإضافية Custom Field في setup/install.py
