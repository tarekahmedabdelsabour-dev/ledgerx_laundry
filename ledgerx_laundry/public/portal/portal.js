window.frappe = window.frappe || {};

window.__ = function (message) {
	const messages = (window.frappe && window.frappe._messages) || {};
	return Object.prototype.hasOwnProperty.call(messages, message) ? messages[message] : message;
};

function fmt(template, ...args) {
	return String(template).replace(/\{(\d+)\}/g, (match, index) => {
		const value = args[Number(index)];
		return value === undefined || value === null ? match : String(value);
	});
}

function h(tag, attrs, ...children) {
	const node = document.createElement(tag);
	Object.entries(attrs || {}).forEach(([key, value]) => {
		if (value === null || value === undefined || value === false) return;
		if (key === "class") node.className = value;
		else if (key === "text") node.textContent = value;
		else if (key === "value") node.value = value;
		else if (key === "checked" || key === "selected" || key === "disabled") node[key] = !!value;
		else if (key.startsWith("on") && typeof value === "function") node.addEventListener(key.slice(2).toLowerCase(), value);
		else node.setAttribute(key, value === true ? "" : String(value));
	});
	children.flat(Infinity).forEach((child) => {
		if (child === null || child === undefined || child === false) return;
		node.append(child instanceof Node ? child : document.createTextNode(String(child)));
	});
	return node;
}

function stripHtml(value) {
	if (value === null || value === undefined) return "";
	if (Array.isArray(value)) return value.map(stripHtml).filter(Boolean).join(" ");
	if (typeof value === "object") return stripHtml(value.message || value.title || "");
	const text = String(value);
	if (!text) return "";
	const doc = new DOMParser().parseFromString(text, "text/html");
	return (doc.body.textContent || "").trim();
}

async function readResponse(response) {
	if (response.redirected && /\/login(?:[?#]|$)/.test(response.url)) {
		window.location.href = response.url;
		throw new Error(__("Please log in to continue"));
	}
	const text = await response.text();
	let data = null;
	try {
		data = text ? JSON.parse(text) : null;
	} catch (error) {
		data = null;
	}
	if (response.ok && data && !data.exc_type && !data._server_messages) {
		return Object.prototype.hasOwnProperty.call(data, "message") ? data.message : data;
	}
	const messages = [];
	if (data && data._server_messages) {
		try {
			const list = JSON.parse(data._server_messages);
			(list || []).forEach((item) => {
				let message = item;
				try {
					const parsed = JSON.parse(item);
					message = parsed && parsed.message ? parsed.message : item;
				} catch (error) {
					message = item;
				}
				const clean = stripHtml(message);
				if (clean) messages.push(clean);
			});
		} catch (error) {
			messages.length = 0;
		}
	}
	if (!messages.length && data) {
		const clean = stripHtml(data.message || data.exc_type || "");
		if (clean) messages.push(clean);
	}
	if (!messages.length) messages.push(__("Something went wrong"));
	throw new Error(messages.join(" "));
}

async function portalCall(method, args) {
	const body = new URLSearchParams();
	Object.entries(args || {}).forEach(([key, value]) => {
		if (value === undefined || value === null) return;
		body.append(key, typeof value === "object" ? JSON.stringify(value) : String(value));
	});
	let response;
	try {
		response = await fetch("/api/method/ledgerx_laundry.portal." + method, {
			method: "POST",
			credentials: "same-origin",
			headers: {
				"X-Frappe-CSRF-Token": (window.frappe && window.frappe.csrf_token) || "",
				"Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
				Accept: "application/json",
			},
			body: body.toString(),
		});
	} catch (error) {
		throw new Error(__("No connection. Check your internet and try again."));
	}
	return readResponse(response);
}

async function uploadProof(file, trip) {
	const data = new FormData();
	data.append("file", file);
	data.append("is_private", "1");
	if (trip) {
		// attached to the trip so its driver, managers and the desk can all open it
		data.append("doctype", "Laundry Trip");
		data.append("docname", trip);
	}
	let response;
	try {
		response = await fetch("/api/method/upload_file", {
			method: "POST",
			credentials: "same-origin",
			headers: {
				"X-Frappe-CSRF-Token": (window.frappe && window.frappe.csrf_token) || "",
				Accept: "application/json",
			},
			body: data,
		});
	} catch (error) {
		throw new Error(__("No connection. Check your internet and try again."));
	}
	const result = await readResponse(response);
	if (!result || !result.file_url) throw new Error(__("The proof photo could not be uploaded"));
	return result.file_url;
}

function showFlash(message, kind) {
	const box = document.getElementById("flash");
	if (!box) return;
	box.textContent = message || "";
	box.className = "lp-alert " + (kind === "ok" ? "lp-alert-ok" : "lp-alert-error");
	box.hidden = !message;
	if (message) box.scrollIntoView({ behavior: "smooth", block: "nearest" });
}

function clearFlash() {
	const box = document.getElementById("flash");
	if (!box) return;
	box.textContent = "";
	box.hidden = true;
}

function setBusy(button, busy, busyLabel) {
	if (!button) return;
	if (busy) {
		if (!button.dataset.label) button.dataset.label = button.textContent;
		button.disabled = true;
		if (busyLabel) button.textContent = busyLabel;
	} else {
		button.disabled = false;
		if (button.dataset.label) button.textContent = button.dataset.label;
	}
}

function formatMoney(amount, currency) {
	const value = Number(amount || 0);
	const text = Number.isFinite(value) ? String(Math.round(value * 100) / 100) : "0";
	return currency ? text + " " + currency : text;
}

function formatDate(value) {
	return value ? String(value) : "—";
}

function closeModal(overlay) {
	if (overlay && overlay.parentNode) overlay.parentNode.removeChild(overlay);
}

function openModal(title, body, actions) {
	const overlay = h("div", { class: "lp-modal-backdrop", role: "presentation" },
		h("div", { class: "lp-modal", role: "dialog", "aria-modal": "true", "aria-label": title },
			h("h2", { class: "lp-modal-title", text: title }),
			h("div", { class: "lp-modal-body" }, body),
			h("div", { class: "lp-modal-actions" }, actions || []),
		),
	);
	overlay.addEventListener("click", (event) => {
		if (event.target === overlay) closeModal(overlay);
	});
	document.body.append(overlay);
	const first = overlay.querySelector("input, textarea, select, button");
	if (first) first.focus();
	return overlay;
}

function field(labelText, control, hintText) {
	return h("label", { class: "lp-field" },
		h("span", { class: "lp-label", text: labelText }),
		control,
		hintText ? h("span", { class: "lp-hint", text: hintText }) : null,
	);
}

async function logout() {
	try {
		await fetch("/api/method/logout", {
			method: "POST",
			credentials: "same-origin",
			headers: { "X-Frappe-CSRF-Token": (window.frappe && window.frappe.csrf_token) || "" },
		});
	} catch (error) {
		// Navigate to login even if the logout request failed.
	}
	window.location.href = "/login";
}

window.Portal = {
	call: portalCall,
	uploadProof,
	h,
	fmt,
	showFlash,
	clearFlash,
	setBusy,
	formatMoney,
	formatDate,
	openModal,
	closeModal,
	field,
	logout,
};
