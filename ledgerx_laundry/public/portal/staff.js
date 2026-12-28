(function () {
"use strict";
const { call, h, fmt, uploadProof, showFlash, clearFlash, setBusy, formatDate, openModal, closeModal, field } = window.Portal;

const state = {
	dashboard: null,
	trip: null,
	showAll: false,
	isManager: false,
};

function byId(id) {
	return document.getElementById(id);
}

function tripStatusLabel(status) {
	return __(status || "");
}

function renderMeta(rows) {
	return h("div", { class: "lp-kv-list" }, rows.filter(Boolean));
}

function kv(label, value) {
	return h("div", { class: "lp-kv" },
		h("span", { class: "lp-muted", text: label }),
		h("span", { text: value }),
	);
}

function bindStatic() {
	byId("logout-btn").addEventListener("click", () => window.Portal.logout());
	byId("refresh-trips").addEventListener("click", () => loadDashboard(state.showAll));
	byId("show-all").addEventListener("change", (event) => {
		state.showAll = event.target.checked;
		loadDashboard(state.showAll);
	});
}

async function boot() {
	await loadDashboard(false);
}

async function loadDashboard(showAll) {
	const box = byId("trips");
	box.textContent = "";
	box.append(h("p", { class: "lp-muted", text: __("Loading...") }));
	try {
		const data = await call("staff_dashboard", { show_all: showAll ? 1 : 0 });
		state.dashboard = data;
		state.isManager = !!data.is_manager;
		byId("brand").textContent = data.brand || "LedgerX Laundry";
		document.title = (data.brand || "LedgerX Laundry") + " — " + __("Staff Portal");
		byId("staff-name").textContent = data.full_name || data.user || "";
		byId("staff-role").textContent = state.isManager ? __("Manager") : __("Driver");
		renderTrips(data.trips || []);
	} catch (error) {
		box.textContent = "";
		showFlash(error.message, "error");
	}
}

function renderTrips(trips) {
	const box = byId("trips");
	box.textContent = "";
	if (!trips.length) {
		box.append(h("div", { class: "lp-empty" },
			h("p", { text: __("No trips") }),
			h("p", { class: "lp-muted", text: __("No trips assigned right now.") }),
		));
		return;
	}
	trips.forEach((trip) => {
		const counts = trip.counts || { total: 0, pending: 0, done: 0, failed: 0 };
		const open = h("button", { type: "button", class: "lp-btn lp-btn-primary", text: __("View trip") });
		open.addEventListener("click", () => openTrip(trip.name));
		const meta = [
			kv(__("Date"), formatDate(trip.trip_date)),
			kv(__("Status"), tripStatusLabel(trip.status)),
		];
		if (trip.driver_name || trip.driver) meta.push(kv(__("Driver"), trip.driver_name || trip.driver));
		if (trip.vehicle) meta.push(kv(__("Vehicle"), trip.vehicle));
		box.append(h("article", { class: "lp-card" },
			h("div", { class: "lp-card-head" },
				h("h2", { class: "lp-card-title", text: trip.name }),
				h("span", { class: "lp-badge", text: tripStatusLabel(trip.status) }),
			),
			renderMeta(meta),
			h("p", { class: "lp-muted", text: fmt(__("{0} pending · {1} done · {2} failed"), counts.pending, counts.done, counts.failed) }),
			h("div", { class: "lp-actions" }, open),
		));
	});
}

async function openTrip(name) {
	clearFlash();
	try {
		const trip = await call("staff_trip", { trip: name });
		state.trip = trip;
		state.isManager = !!trip.is_manager;
		renderTrip();
		byId("view-list").hidden = true;
		byId("view-trip").hidden = false;
		window.scrollTo({ top: 0, behavior: "smooth" });
	} catch (error) {
		showFlash(error.message, "error");
	}
}

function backToList() {
	state.trip = null;
	byId("view-trip").hidden = true;
	byId("view-list").hidden = false;
	loadDashboard(state.showAll);
}

function kindLabel(kind) {
	return kind === "Pickup" ? __("Pickup") : __("Delivery");
}

function proofLink(url) {
	if (!url) return null;
	return h("p", {},
		h("a", { class: "lp-link", href: url, target: "_blank", rel: "noopener", text: __("View proof") }),
	);
}

function renderTrip() {
	const view = byId("view-trip");
	view.textContent = "";
	const data = state.trip;
	if (!data || !data.trip) return;
	const trip = data.trip;
	const counts = data.counts || { total: 0, pending: 0, done: 0, failed: 0 };
	const header = h("div", { class: "lp-detail-top" },
		h("div", {},
			h("h2", { class: "lp-section-title", text: fmt(__("Trip {0}"), trip.name) }),
			h("span", { class: "lp-badge", text: tripStatusLabel(trip.status) }),
		),
		h("div", { class: "lp-actions" },
			h("button", { type: "button", class: "lp-btn lp-btn-quiet", text: __("Back to trips"), onclick: backToList }),
			h("button", { type: "button", class: "lp-btn lp-btn-quiet", text: __("Refresh trip"), onclick: () => openTrip(trip.name) }),
		),
	);
	view.append(header);
	const meta = [
		kv(__("Date"), formatDate(trip.trip_date)),
		trip.driver_name || trip.driver ? kv(__("Driver"), trip.driver_name || trip.driver) : null,
		trip.vehicle ? kv(__("Vehicle"), trip.vehicle) : null,
	];
	view.append(renderMeta(meta));
	view.append(h("p", { class: "lp-muted", text: fmt(__("{0} pending · {1} done · {2} failed"), counts.pending, counts.done, counts.failed) }));
	const stopsBox = h("div", { class: "lp-stops" });
	(data.stops || []).forEach((stop) => stopsBox.append(renderStop(stop)));
	if (!(data.stops || []).length) {
		stopsBox.append(h("p", { class: "lp-muted", text: __("No stops on this trip.") }));
	}
	view.append(stopsBox);
}

function renderStop(stop) {
	const card = h("article", { class: "lp-card lp-stop" });
	card.append(h("div", { class: "lp-card-head" },
		h("h3", { class: "lp-card-title", text: fmt(__("Stop {0}"), stop.idx) }),
		h("div", { class: "lp-badges" },
			h("span", { class: "lp-badge lp-badge-kind", text: kindLabel(stop.kind) }),
			h("span", { class: "lp-badge", text: __(stop.status || "") }),
		),
	));
	const phone = stop.contact_phone
		? h("a", { class: "lp-link", href: "tel:" + String(stop.contact_phone).replace(/[^0-9+]/g, ""), text: fmt(__("Phone: {0}"), stop.contact_phone) })
		: null;
	card.append(renderMeta([
		kv(__("Order"), stop.order),
		kv(__("Customer"), stop.customer_name || "—"),
		phone ? h("div", { class: "lp-kv" }, h("span", { class: "lp-muted", text: __("Phone") }), phone) : null,
		kv(__("Address"), stop.address || "—"),
		stop.window ? kv(__("Time window"), stop.window) : null,
		kv(__("Pieces ready"), fmt(__("{0} of {1}"), stop.pieces_ready, stop.pieces)),
		kv(__("Order status"), __(stop.order_status || "")),
	]));
	if (stop.order_cancelled) {
		card.append(h("p", { class: "lp-warning", text: __("This order is cancelled.") }));
	}
	if (stop.status === "Pending") {
		if (stop.kind === "Delivery" && stop.order_status !== "Ready" && !stop.order_cancelled) {
			card.append(h("p", { class: "lp-hint", text: __("The pieces are not ready yet.") }));
		}
		const complete = h("button", { type: "button", class: "lp-btn lp-btn-primary", text: stop.kind === "Pickup" ? __("Confirm pickup") : __("Confirm delivery") });
		complete.disabled = !!stop.order_cancelled;
		complete.addEventListener("click", () => openCompleteDialog(stop));
		const fail = h("button", { type: "button", class: "lp-btn lp-btn-danger", text: __("Mark as failed") });
		// a stop on a cancelled order can only be cleared by marking it failed (with a reason)
		fail.addEventListener("click", () => openFailDialog(stop));
		card.append(h("div", { class: "lp-actions" }, complete, fail));
	} else {
		const doneMeta = [
			stop.done_on ? kv(__("Done on"), formatDate(stop.done_on)) : null,
			stop.recipient_name ? kv(__("Recipient"), stop.recipient_name) : null,
			stop.verified_by ? kv(__("Verified by"), __(stop.verified_by)) : null,
		];
		card.append(renderMeta(doneMeta));
		if (stop.note) card.append(h("p", { class: "lp-note", text: fmt(__("Note: {0}"), stop.note) }));
		card.append(proofLink(stop.proof_photo));
	}
	return card;
}

function modalErrorBox() {
	return h("p", { class: "lp-alert lp-alert-error", hidden: true });
}

function setModalError(box, message) {
	box.textContent = message || "";
	box.hidden = !message;
}

function filedInput(attributes) {
	return h("input", Object.assign({ class: "lp-input" }, attributes || {}));
}

async function fileValue(input) {
	const file = input && input.files && input.files[0];
	if (!file) return null;
	return uploadProof(file, state.trip && state.trip.trip ? state.trip.trip.name : "");
}

function openCompleteDialog(stop) {
	const errorBox = modalErrorBox();
	const codeInput = filedInput({ type: "text", inputmode: "numeric", autocomplete: "one-time-code", maxlength: "8", placeholder: "••••" });
	const recipientInput = filedInput({ type: "text", maxlength: "140" });
	const proofInput = filedInput({ type: "file", accept: "image/jpeg,image/png,image/gif" });
	const noteInput = filedInput({ type: "text", maxlength: "300" });
	const reasonInput = filedInput({ type: "text", maxlength: "300" });
	reasonInput.disabled = true;
	const overrideCheck = h("input", { type: "checkbox" });
	const overrideWrap = h("label", { class: "lp-check" }, overrideCheck, h("span", { text: __("Manager Override") }));
	const reasonField = field(__("Manager override reason"), reasonInput, __("If a reason is entered, the handover is recorded as a manager override and the code is not required."));
	reasonField.hidden = true;
	reasonInput.required = false;
	if (state.isManager) {
		overrideCheck.addEventListener("change", () => {
			const on = overrideCheck.checked;
			reasonField.hidden = !on;
			reasonInput.disabled = !on;
			reasonInput.required = on;
			codeInput.disabled = on;
			codeInput.required = !on;
			setModalError(errorBox, "");
		});
	}
	const intro = stop.kind === "Pickup"
		? __("Ask the customer for the pickup code.")
		: __("Ask the customer for the delivery code.");
	const recipientLabel = stop.kind === "Pickup" ? __("Who handed over the pieces?") : __("Who received the pieces?");
	const body = h("div", {},
		h("p", { class: "lp-muted", text: stop.order + " — " + (stop.customer_name || "") }),
		h("p", { class: "lp-hint", text: intro }),
		errorBox,
		field(__("Handover Code"), codeInput, __("Enter the 4-digit code from the customer.")),
		field(__("Received From / Handed To"), recipientInput, recipientLabel),
		field(__("Proof Photo"), proofInput, __("Optional")),
		field(__("Note"), noteInput, __("Optional")),
		state.isManager ? overrideWrap : null,
		state.isManager ? reasonField : null,
	);
	const cancel = h("button", { type: "button", class: "lp-btn lp-btn-quiet", text: __("Cancel") });
	const confirm = h("button", { type: "button", class: "lp-btn lp-btn-primary", text: __("Confirm handover") });
	const title = fmt(__("Confirm {0}"), kindLabel(stop.kind));
	const overlay = openModal(title, body, [cancel, confirm]);
	cancel.addEventListener("click", () => closeModal(overlay));
	confirm.addEventListener("click", async () => {
		setModalError(errorBox, "");
		const override = state.isManager && overrideCheck.checked;
		if (override) {
			if (!reasonInput.value.trim()) {
				setModalError(errorBox, __("Enter the manager override reason."));
				return;
			}
		} else if (!codeInput.value.trim()) {
			setModalError(errorBox, __("Enter the handover code."));
			return;
		}
		setBusy(confirm, true, __("Saving..."));
		try {
			const photo = await fileValue(proofInput);
			const args = {
				trip: state.trip.trip.name,
				stop: stop.name,
				code: codeInput.value.trim(),
				recipient_name: recipientInput.value.trim(),
				proof_photo: photo || "",
				note: noteInput.value.trim(),
			};
			if (override) args.override_reason = reasonInput.value.trim();
			const updated = await call("staff_complete_stop", args);
			state.trip = updated;
			state.isManager = !!updated.is_manager;
			closeModal(overlay);
			renderTrip();
			showFlash(__("Handover confirmed"), "ok");
		} catch (error) {
			setModalError(errorBox, error.message);
		} finally {
			setBusy(confirm, false);
		}
	});
}

function openFailDialog(stop) {
	const errorBox = modalErrorBox();
	const reasonInput = h("textarea", { class: "lp-input lp-textarea", rows: "3", maxlength: "300", placeholder: __("Why could this stop not be completed?") });
	const proofInput = filedInput({ type: "file", accept: "image/jpeg,image/png,image/gif" });
	const body = h("div", {},
		h("p", { class: "lp-muted", text: stop.order + " — " + (stop.customer_name || "") }),
		errorBox,
		field(__("Reason for failure"), reasonInput),
		field(__("Proof Photo"), proofInput, __("Optional")),
	);
	const cancel = h("button", { type: "button", class: "lp-btn lp-btn-quiet", text: __("Cancel") });
	const confirm = h("button", { type: "button", class: "lp-btn lp-btn-danger", text: __("Submit") });
	const overlay = openModal(__("Mark as failed"), body, [cancel, confirm]);
	cancel.addEventListener("click", () => closeModal(overlay));
	confirm.addEventListener("click", async () => {
		setModalError(errorBox, "");
		const reason = reasonInput.value.trim();
		if (reason.length < 3) {
			setModalError(errorBox, __("Enter at least 3 characters."));
			return;
		}
		setBusy(confirm, true, __("Saving..."));
		try {
			const photo = await fileValue(proofInput);
			const updated = await call("staff_fail_stop", {
				trip: state.trip.trip.name,
				stop: stop.name,
				reason,
				proof_photo: photo || "",
			});
			state.trip = updated;
			state.isManager = !!updated.is_manager;
			closeModal(overlay);
			renderTrip();
			showFlash(__("Stop recorded as failed"), "ok");
		} catch (error) {
			setModalError(errorBox, error.message);
		} finally {
			setBusy(confirm, false);
		}
	});
}

document.addEventListener("DOMContentLoaded", () => {
	bindStatic();
	boot();
});
})();
