(function () {
"use strict";
const { call, h, fmt } = window.Portal;

const state = {
	profile: null,
	currency: null,
	deliveryFee: 0,
	services: [],
	lines: [],
	fulfillment: "Branch Drop-off",
	quote: null,
	orders: [],
	currentOrder: null,
};

const HOME = "Home Pickup & Delivery";

function byId(id) {
	return document.getElementById(id);
}

function newLine() {
	return { service: "", description: "", qty: "1", kilos: "", length: "", width: "" };
}

function serviceFor(name) {
	return state.services.find((item) => item.name === name) || null;
}

function money(value) {
	return window.Portal.formatMoney(value, state.currency);
}

function statusLabel(status) {
	return __(status || "");
}

function labelForFulfillment(value) {
	return value === HOME ? __("Home Pickup & Delivery") : __("Branch Drop-off");
}

function staleQuote() {
	state.quote = null;
	renderQuote();
}

function bindStatic() {
	document.querySelectorAll("[data-tab]").forEach((button) => {
		button.addEventListener("click", () => switchTab(button.dataset.tab));
	});
	document.querySelectorAll("input[name='fulfillment']").forEach((input) => {
		input.addEventListener("change", () => {
			if (input.checked) {
				state.fulfillment = input.value;
				updateFulfillment();
			}
		});
	});
	byId("add-line").addEventListener("click", () => {
		if (state.lines.length >= 30) {
			window.Portal.showFlash(__("You can add up to 30 pieces in one order."), "error");
			return;
		}
		state.lines.push(newLine());
		staleQuote();
		renderLines();
	});
	byId("calc-quote").addEventListener("click", calculateQuote);
	byId("order-form").addEventListener("submit", submitOrder);
	byId("logout-btn").addEventListener("click", () => window.Portal.logout());
	byId("refresh-orders").addEventListener("click", loadOrders);
}

function switchTab(tab) {
	document.querySelectorAll("[data-tab]").forEach((button) => {
		const active = button.dataset.tab === tab;
		button.classList.toggle("lp-tab-active", active);
		button.setAttribute("aria-selected", active ? "true" : "false");
	});
	byId("tab-order").hidden = tab !== "order";
	byId("tab-orders").hidden = tab !== "orders";
	if (tab === "orders") showOrderList();
}

function showOrderList() {
	byId("order-detail").hidden = true;
	byId("orders-list-wrap").hidden = false;
	state.currentOrder = null;
}

async function boot() {
	try {
		const profile = await call("portal_profile");
		state.profile = profile;
		state.currency = profile.currency;
		state.deliveryFee = Number(profile.delivery_fee || 0);
		byId("brand").textContent = profile.brand;
		document.title = profile.brand + " — " + __("Customer Portal");
		byId("greeting").textContent = fmt(__("Welcome, {0}"), profile.full_name || profile.email || "");
		byId("contact-phone").value = profile.phone || "";
		const catalogue = await call("portal_services");
		state.services = catalogue.services || [];
		state.currency = catalogue.currency || state.currency;
		state.deliveryFee = Number(catalogue.delivery_fee || state.deliveryFee || 0);
		state.lines = [newLine()];
		renderLines();
		updateFulfillment();
		await loadOrders();
	} catch (error) {
		window.Portal.showFlash(error.message, "error");
		byId("tab-order").classList.add("lp-disabled");
	}
}

function updateFulfillment() {
	const home = state.fulfillment === HOME;
	byId("home-fields").hidden = !home;
	const note = byId("delivery-fee-note");
	if (home && state.deliveryFee > 0) {
		note.textContent = fmt(__("Home pickup and delivery fee: {0}"), money(state.deliveryFee));
		note.hidden = false;
	} else {
		note.textContent = home ? "" : __("No delivery fee for branch drop-off.");
		note.hidden = home;
	}
	staleQuote();
}

function renderLines() {
	const box = byId("lines");
	box.textContent = "";
	state.lines.forEach((line, index) => {
		const service = serviceFor(line.service);
		const categories = [];
		state.services.forEach((item) => {
			if (!categories.includes(item.category)) categories.push(item.category);
		});
		const select = h("select", { class: "lp-input", "aria-label": __("Service") },
			h("option", { value: "", text: __("Choose a service") }),
			categories.map((category) => {
				const group = document.createElement("optgroup");
				group.label = __(category || "");
				state.services.filter((item) => item.category === category).forEach((item) => {
					const option = document.createElement("option");
					option.value = item.name;
					option.textContent = fmt(__("{0} — {1} · {2}"), item.label, __(item.method), money(item.rate));
					group.append(option);
				});
				return group;
			}),
		);
		select.value = line.service || "";
		select.addEventListener("change", () => {
			line.service = select.value;
			const chosen = serviceFor(line.service);
			if (chosen && !line.qty) line.qty = "1";
			staleQuote();
			renderLines();
		});

		const fields = [
			window.Portal.field(__("Service"), select, service
				? fmt(__("{0} · {1} per unit"), __(service.method), money(service.rate))
				: __("Choose a service to see its price.")),
		];
		if (service) {
			fields.push(window.Portal.field(__("Quantity"),
				h("input", { class: "lp-input", type: "number", min: "0", step: "any", inputmode: "decimal", value: line.qty,
					oninput: (event) => { line.qty = event.target.value; staleQuote(); } })));
			if (service.method === "Per Kilo") {
				fields.push(window.Portal.field(__("Kilos"),
					h("input", { class: "lp-input", type: "number", min: "0", step: "any", inputmode: "decimal", value: line.kilos,
						oninput: (event) => { line.kilos = event.target.value; staleQuote(); } })));
			}
			if (service.method === "Per Square Metre") {
				fields.push(window.Portal.field(__("Length (m)"),
					h("input", { class: "lp-input", type: "number", min: "0", step: "any", inputmode: "decimal", value: line.length,
						oninput: (event) => { line.length = event.target.value; staleQuote(); } })));
				fields.push(window.Portal.field(__("Width (m)"),
					h("input", { class: "lp-input", type: "number", min: "0", step: "any", inputmode: "decimal", value: line.width,
						oninput: (event) => { line.width = event.target.value; staleQuote(); } })));
			}
			fields.push(window.Portal.field(__("Description"),
				h("input", { class: "lp-input", type: "text", maxlength: "140", value: line.description || "",
					oninput: (event) => { line.description = event.target.value; } }), __("Optional")));
		}
		const remove = h("button", { type: "button", class: "lp-btn lp-btn-quiet", text: __("Remove") });
		remove.addEventListener("click", () => {
			if (state.lines.length <= 1) {
				state.lines[0] = newLine();
			} else {
				state.lines.splice(index, 1);
			}
			staleQuote();
			renderLines();
		});
		box.append(h("article", { class: "lp-line" },
			h("div", { class: "lp-line-head" },
				h("strong", { text: fmt(__("Piece {0}"), index + 1) }),
				remove),
			h("div", { class: "lp-grid" }, fields)));
	});
}

function linePayload() {
	return state.lines.map((line) => ({
		service: line.service,
		description: line.description || "",
		qty: line.qty,
		kilos: line.kilos === "" ? null : line.kilos,
		length: line.length === "" ? null : line.length,
		width: line.width === "" ? null : line.width,
	}));
}

async function calculateQuote() {
	const button = byId("calc-quote");
	window.Portal.setBusy(button, true, __("Calculating..."));
	try {
		const quote = await call("portal_quote", { fulfillment: state.fulfillment, lines: linePayload() });
		state.quote = quote;
		renderQuote();
		window.Portal.clearFlash();
	} catch (error) {
		window.Portal.showFlash(error.message, "error");
	} finally {
		window.Portal.setBusy(button, false);
	}
}

function renderQuote() {
	const box = byId("quote-box");
	box.textContent = "";
	if (!state.quote) {
		box.hidden = true;
		return;
	}
	box.hidden = false;
	const quote = state.quote;
	box.append(h("h2", { class: "lp-section-title", text: __("Price summary") }));
	(quote.rows || []).forEach((row) => {
		const details = [];
		if (row.pricing_method === "Per Kilo") details.push(__("Kilos") + ": " + row.kilos);
		if (row.pricing_method === "Per Square Metre") details.push(row.length + " × " + row.width + " " + __("m"));
		details.push(__("Quantity") + ": " + row.qty);
		box.append(h("div", { class: "lp-summary-row" },
			h("span", {},
				h("strong", { text: row.service }),
				row.description ? h("small", { class: "lp-muted", text: " — " + row.description }) : null,
				h("small", { class: "lp-muted", text: " (" + details.join(" · ") + ")" }),
			),
			h("span", { text: money(row.amount) }),
		));
	});
	box.append(h("div", { class: "lp-summary-total" },
		h("span", { text: __("Subtotal") }, ),
		h("span", { text: money(quote.subtotal) }),
	));
	box.append(h("div", { class: "lp-summary-row" },
		h("span", { text: __("Delivery fee") }),
		h("span", { text: money(quote.delivery_fee) }),
	));
	box.append(h("div", { class: "lp-summary-total lp-grand-total" },
		h("span", { text: __("Total") }),
		h("span", { text: money(quote.total) }),
	));
}

function renderPlaced(order) {
	const box = byId("placed");
	box.textContent = "";
	box.hidden = false;
	box.append(h("h2", { class: "lp-section-title", text: __("Your order has been placed") }));
	box.append(h("p", { class: "lp-placed-number", text: fmt(__("Order number: {0}"), order.order) }));
	const codes = order.codes || {};
	const home = order.fulfillment === HOME;
	if (codes.pickup_code) {
		box.append(h("div", { class: "lp-code-box" },
			h("span", { class: "lp-label", text: __("Pickup Code") }),
			h("strong", { class: "lp-code", text: codes.pickup_code }),
			h("small", { class: "lp-hint", text: __("Give this code to the driver when handing over the pieces.") }),
		));
	}
	if (codes.delivery_code) {
		box.append(h("div", { class: "lp-code-box" },
			h("span", { class: "lp-label", text: __("Delivery Code") }),
			h("strong", { class: "lp-code", text: codes.delivery_code }),
			h("small", { class: "lp-hint", text: __("Give this code to the driver when receiving the clean pieces.") }),
		));
	} else if (home) {
		box.append(h("p", { class: "lp-hint", text: __("Delivery code appears when the order is ready.") }));
	} else {
		box.append(h("p", { class: "lp-hint", text: __("You can follow your order from My Orders.") }));
	}
	const track = h("button", { type: "button", class: "lp-btn lp-btn-primary", text: __("Track order") });
	track.addEventListener("click", () => openOrder(order.order));
	box.append(h("div", { class: "lp-actions" }, track));
}

async function submitOrder(event) {
	event.preventDefault();
	const button = byId("submit-order");
	window.Portal.setBusy(button, true, __("Submitting..."));
	try {
		const result = await call("portal_create_order", {
			fulfillment: state.fulfillment,
			contact_phone: byId("contact-phone").value.trim(),
			pickup_address: byId("pickup-address").value.trim(),
			delivery_address: byId("delivery-address").value.trim(),
			note: byId("order-note").value.trim(),
			lines: linePayload(),
		});
		state.lines = [newLine()];
		state.quote = null;
		byId("order-note").value = "";
		byId("pickup-address").value = "";
		byId("delivery-address").value = "";
		renderLines();
		renderQuote();
		renderPlaced(result);
		window.Portal.showFlash(__("Your order has been placed"), "ok");
		byId("placed").scrollIntoView({ behavior: "smooth", block: "nearest" });
		await loadOrders();
	} catch (error) {
		window.Portal.showFlash(error.message, "error");
	} finally {
		window.Portal.setBusy(button, false);
	}
}

async function loadOrders() {
	const box = byId("orders-list");
	try {
		const data = await call("portal_orders");
		state.orders = data.orders || [];
		renderOrders();
	} catch (error) {
		window.Portal.showFlash(error.message, "error");
	}
}

function renderOrders() {
	const box = byId("orders-list");
	box.textContent = "";
	if (!state.orders.length) {
		box.append(h("div", { class: "lp-empty" },
			h("p", { text: __("No orders yet") }),
			h("p", { class: "lp-muted", text: __("Start your first order from the new order tab.") }),
		));
		return;
	}
	state.orders.forEach((order) => {
		const actions = [];
		const details = h("button", { type: "button", class: "lp-btn lp-btn-primary", text: __("Order details") });
		details.addEventListener("click", () => openOrder(order.order));
		actions.push(details);
		if (order.can_cancel) {
			const cancel = h("button", { type: "button", class: "lp-btn lp-btn-danger", text: __("Cancel Order") });
			cancel.addEventListener("click", () => cancelOrder(order.order));
			actions.push(cancel);
		}
		box.append(h("article", { class: "lp-card" },
			h("div", { class: "lp-card-head" },
				h("h2", { class: "lp-card-title", text: order.order }),
				h("span", { class: "lp-badge", text: statusLabel(order.status) }),
			),
			h("p", { class: "lp-muted", text: fmt(__("Ordered on {0}"), window.Portal.formatDate(order.received_on)) }),
			h("p", { text: fmt(__("Pieces: {0} delivered of {1}"), order.pieces_delivered, order.pieces) }),
			h("p", { class: "lp-card-total", text: money(order.total) }),
			h("div", { class: "lp-actions" }, actions),
		));
	});
}

async function cancelOrder(orderName) {
	if (!window.confirm(__("Cancel this order?"))) return;
	try {
		await call("portal_cancel_order", { order: orderName });
		window.Portal.showFlash(__("Order cancelled"), "ok");
		await loadOrders();
		if (state.currentOrder && state.currentOrder.order === orderName) {
			await openOrder(orderName);
		}
	} catch (error) {
		window.Portal.showFlash(error.message, "error");
	}
}

async function openOrder(orderName) {
	try {
		const order = await call("portal_order", { order: orderName });
		switchTab("orders");
		state.currentOrder = order;
		renderOrderDetail(order);
		byId("orders-list-wrap").hidden = true;
		byId("order-detail").hidden = false;
		byId("order-detail").scrollIntoView({ behavior: "smooth", block: "start" });
	} catch (error) {
		window.Portal.showFlash(error.message, "error");
	}
}

function detailRow(label, value) {
	return h("div", { class: "lp-kv" },
		h("span", { class: "lp-muted", text: label }),
		h("span", { text: value }),
	);
}

function renderOrderDetail(order) {
	const box = byId("order-detail");
	box.textContent = "";
	const back = h("button", { type: "button", class: "lp-btn lp-btn-quiet", text: __("Back") });
	back.addEventListener("click", showOrderList);
	box.append(h("div", { class: "lp-detail-top" },
		h("div", {},
			h("h2", { class: "lp-section-title", text: order.order }),
			h("span", { class: "lp-badge", text: statusLabel(order.status) }),
		),
		back,
	));
	box.append(h("div", { class: "lp-kv-list" },
		detailRow(__("Fulfillment"), labelForFulfillment(order.fulfillment)),
		detailRow(__("Received On"), window.Portal.formatDate(order.received_on)),
		order.promised_on ? detailRow(__("Promised For"), window.Portal.formatDate(order.promised_on)) : null,
		order.ready_on ? detailRow(__("Ready On"), window.Portal.formatDate(order.ready_on)) : null,
		order.picked_up_on ? detailRow(__("Picked Up On"), window.Portal.formatDate(order.picked_up_on)) : null,
		order.delivered_on ? detailRow(__("Delivered On"), window.Portal.formatDate(order.delivered_on)) : null,
		order.pickup_address ? detailRow(__("Pickup Address"), order.pickup_address) : null,
		order.delivery_address ? detailRow(__("Delivery Address"), order.delivery_address) : null,
	));

	const codes = order.codes || {};
	const home = order.fulfillment === HOME;
	if (!order.cancelled && (codes.pickup_code || codes.delivery_code || (home && order.status !== "Delivered"))) {
		const codeBox = h("div", { class: "lp-code-section" },
			h("h3", { class: "lp-subtitle", text: __("Handover codes") }));
		if (codes.pickup_code) {
			codeBox.append(h("div", { class: "lp-code-box" },
				h("span", { class: "lp-label", text: __("Pickup Code") }),
				h("strong", { class: "lp-code", text: codes.pickup_code }),
				h("small", { class: "lp-hint", text: __("Give this code to the driver when handing over the pieces.") }),
			));
		}
		if (codes.delivery_code) {
			codeBox.append(h("div", { class: "lp-code-box" },
				h("span", { class: "lp-label", text: __("Delivery Code") }),
				h("strong", { class: "lp-code", text: codes.delivery_code }),
				h("small", { class: "lp-hint", text: __("Give this code to the driver when receiving the clean pieces.") }),
			));
		} else if (home && order.status !== "Delivered") {
			codeBox.append(h("p", { class: "lp-hint", text: __("Delivery code appears when the order is ready.") }));
		}
		box.append(codeBox);
	}

	box.append(h("h3", { class: "lp-subtitle", text: __("Pieces") }));
	const items = h("div", { class: "lp-items" });
	(order.items || []).forEach((item) => {
		const parts = [__(item.pricing_method || "")];
		if (item.pricing_method === "Per Kilo") parts.push(__("Kilos") + ": " + item.kilos);
		if (item.pricing_method === "Per Square Metre") {
			parts.push(item.length + " × " + item.width + " " + __("m"));
		}
		parts.push(__("Quantity") + ": " + item.qty);
		items.append(h("article", { class: "lp-item" },
			h("div", { class: "lp-item-head" },
				h("strong", { text: item.service }),
				h("span", { class: "lp-badge", text: __(item.stage || "") }),
			),
			item.description ? h("p", { class: "lp-muted", text: item.description }) : null,
			h("p", { class: "lp-hint", text: parts.join(" · ") }),
			h("p", { class: "lp-item-amount", text: money(item.amount) }),
		));
	});
	box.append(items);

	const totals = h("div", { class: "lp-summary" },
		h("div", { class: "lp-summary-row" }, h("span", { text: __("Subtotal") }), h("span", { text: money(order.subtotal) })),
		Number(order.discount || 0) ? h("div", { class: "lp-summary-row" },
			h("span", { text: __("Discount") }), h("span", { text: "− " + money(order.discount) })) : null,
		h("div", { class: "lp-summary-row" }, h("span", { text: __("Delivery fee") }), h("span", { text: money(order.delivery_fee) })),
		h("div", { class: "lp-summary-total lp-grand-total" }, h("span", { text: __("Total") }), h("span", { text: money(order.total) })),
	);
	box.append(totals);
	if (order.customer_note) box.append(h("p", { class: "lp-note", text: __("Notes") + ": " + order.customer_note }));
	if (order.can_cancel) {
		const cancel = h("button", { type: "button", class: "lp-btn lp-btn-danger", text: __("Cancel Order") });
		cancel.addEventListener("click", () => cancelOrder(order.order));
		box.append(h("div", { class: "lp-actions" }, cancel));
	}
}

document.addEventListener("DOMContentLoaded", () => {
	bindStatic();
	boot();
});
})();
