frappe.ui.form.on("Print Machine", {
	setup(frm) {
		// لا يُربط بالقسط إلا سند صرف اختيرت فيه هذه الآلة
		frm.set_query("payment_voucher", "installments", () => ({ filters: { print_machine: frm.doc.name, docstatus: ["<", 2] } }));
	},
});
