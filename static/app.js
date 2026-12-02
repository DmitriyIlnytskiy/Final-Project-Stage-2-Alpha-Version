let { token, role: userRole, fullName: userName } = getSession();

async function initWorkspace() {
    ({ token, role: userRole, fullName: userName } = getSession());
    if (!token) {
        window.location.href = "/";
        return;
    }

    document.body.classList.remove("role-client", "role-mechanic", "role-admin");
    document.body.classList.add("workspace-page", `role-${userRole}`);
    document.getElementById("currentUserLabel").innerText = `${userName} (${userRole.toUpperCase()})`;

    document.getElementById("clientPanel").classList.toggle("hidden", userRole !== "client");
    document.getElementById("mechanicPanel").classList.toggle("hidden", userRole !== "mechanic");
    document.getElementById("adminPanel").classList.toggle("hidden", userRole !== "admin");
    document.getElementById("adminCatalogSection").classList.toggle("hidden", userRole !== "admin");

    setStatus(`Active workspace for ${userName} [${userRole.toUpperCase()}]`);
    await refreshData();
}

async function refreshData() {
    const ordRes = await fetch("/orders/", { headers: authHeaders() });
    if (ordRes.status === 401) {
        logout();
        return;
    }

    if (ordRes.ok) {
        const orders = await ordRes.json();
        updateOrderKPIs(orders);
        document.getElementById("ordersTableBody").innerHTML = orders.map(o => {
            const canDelete = (userRole === "admin" || userRole === "client") && o.status !== "Completed";
            const actionBtn = canDelete
                ? `<button type="button" class="danger sm" onclick="deleteOrder(${o.id})">Delete</button>`
                : `<span style="color:#94a3b8;">&mdash;</span>`;
            return `
                <tr>
                    <td>#${o.id}</td>
                    <td>${o.vehicle_id}</td>
                    <td>${o.client_id}</td>
                    <td>${o.mechanic_id || "Unassigned"}</td>
                    <td><span class="badge-status st-${escapeHtml(o.status)}">${escapeHtml(o.status)}</span></td>
                    <td>${escapeHtml(o.notes || "")}</td>
                    <td>$${Number(o.total_cost).toFixed(2)}</td>
                    <td>${actionBtn}</td>
                </tr>
            `;
        }).join("");
    }

    if (userRole === "client") {
        const vRes = await fetch("/vehicles/my", { headers: authHeaders() });
        if (vRes.ok) {
            const vehicles = await vRes.json();
            document.getElementById("clientVehicleSelect").innerHTML = vehicles.map(v =>
                `<option value="${v.id}">#${v.id} &mdash; ${escapeHtml(v.model)} (${escapeHtml(v.vin)})</option>`
            ).join("");
        }
    }

    if (userRole === "mechanic") {
        const [sRes, pRes] = await Promise.all([
            fetch("/catalog/services", { headers: authHeaders() }),
            fetch("/catalog/parts", { headers: authHeaders() })
        ]);
        if (sRes.ok) {
            const services = await sRes.json();
            document.getElementById("serviceSelect").innerHTML = services.map(s =>
                `<option value="${s.id}">${escapeHtml(s.title)} ($${Number(s.base_price).toFixed(2)})</option>`
            ).join("");
        }
        if (pRes.ok) {
            const parts = await pRes.json();
            document.getElementById("partSelect").innerHTML = parts.map(p =>
                `<option value="${p.id}">${escapeHtml(p.name)} ($${Number(p.price).toFixed(2)} | Stock: ${p.stock_quantity})</option>`
            ).join("");
        }
    }

    if (userRole === "admin") {
        const [mRes, cRes, pRes, sRes] = await Promise.all([
            fetch("/users/mechanics", { headers: authHeaders() }),
            fetch("/catalog/categories", { headers: authHeaders() }),
            fetch("/catalog/parts", { headers: authHeaders() }),
            fetch("/catalog/services", { headers: authHeaders() })
        ]);
        if (mRes.ok) {
            const mechs = await mRes.json();
            document.getElementById("mechanicSelect").innerHTML = mechs.map(m =>
                `<option value="${m.id}">#${m.id} &mdash; ${escapeHtml(m.full_name)} (${escapeHtml(m.email)})</option>`
            ).join("");
        }
        if (cRes.ok) {
            const cats = await cRes.json();
            document.getElementById("newSrvCatId").innerHTML = cats.map(c =>
                `<option value="${c.id}">#${c.id} &mdash; ${escapeHtml(c.name)}</option>`
            ).join("");
        }
        if (pRes.ok) {
            const parts = await pRes.json();
            document.getElementById("partsTableBody").innerHTML = parts.map(p => `
                <tr>
                    <td>${escapeHtml(p.part_code)}</td>
                    <td>${escapeHtml(p.name)}</td>
                    <td>$${Number(p.price).toFixed(2)}</td>
                    <td>${p.stock_quantity}</td>
                    <td>
                        <button type="button" class="secondary sm" onclick='editPart(${JSON.stringify(p)})'>Edit</button>
                        <button type="button" class="danger sm" onclick="deletePart(${p.id})">Delete</button>
                    </td>
                </tr>
            `).join("");
        }
        if (sRes.ok) {
            const services = await sRes.json();
            document.getElementById("servicesTableBody").innerHTML = services.map(s => `
                <tr>
                    <td>#${s.id}</td>
                    <td>${escapeHtml(s.title)}</td>
                    <td>${s.category_id}</td>
                    <td>$${Number(s.base_price).toFixed(2)}</td>
                    <td>
                        <button type="button" class="secondary sm" onclick='editService(${JSON.stringify(s)})'>Edit</button>
                        <button type="button" class="danger sm" onclick="deleteService(${s.id})">Delete</button>
                    </td>
                </tr>
            `).join("");
        }
    }
}

async function createStaffAccount() {
    const res = await fetch("/users/staff", {
        method: "POST",
        headers: authHeaders(),
        body: JSON.stringify({
            full_name: document.getElementById("staffName").value,
            email: document.getElementById("staffEmail").value,
            password: document.getElementById("staffPass").value,
            role: document.getElementById("staffRole").value
        })
    });
    const data = await res.json();
    if (res.ok) {
        setStatus(`Created ${data.role} account for ${data.email}`);
        document.getElementById("staffName").value = "";
        document.getElementById("staffEmail").value = "";
        document.getElementById("staffPass").value = "";
        refreshData();
    } else {
        setStatus(`Error: ${formatError(data.detail)}`, true);
    }
}

async function editPart(part) {
    const name = prompt("Part name:", part.name);
    if (name === null) return;
    const priceRaw = prompt("Price ($):", part.price);
    if (priceRaw === null) return;
    const stockRaw = prompt("Stock quantity:", part.stock_quantity);
    if (stockRaw === null) return;

    const res = await fetch(`/catalog/parts/${part.id}`, {
        method: "PATCH",
        headers: authHeaders(),
        body: JSON.stringify({
            name: name.trim(),
            price: parseFloat(priceRaw),
            stock_quantity: parseInt(stockRaw, 10)
        })
    });
    const data = await res.json();
    res.ok ? (setStatus(`Updated part ${data.part_code}`), refreshData()) : setStatus(`Error: ${formatError(data.detail)}`, true);
}

async function deletePart(partId) {
    if (!confirm(`Delete part #${partId}?`)) return;
    const res = await fetch(`/catalog/parts/${partId}`, { method: "DELETE", headers: authHeaders() });
    const data = await res.json();
    res.ok ? (setStatus(data.detail), refreshData()) : setStatus(`Error: ${formatError(data.detail)}`, true);
}

async function editService(srv) {
    const title = prompt("Service title:", srv.title);
    if (title === null) return;
    const priceRaw = prompt("Base price ($):", srv.base_price);
    if (priceRaw === null) return;

    const res = await fetch(`/catalog/services/${srv.id}`, {
        method: "PATCH",
        headers: authHeaders(),
        body: JSON.stringify({
            title: title.trim(),
            base_price: parseFloat(priceRaw)
        })
    });
    const data = await res.json();
    res.ok ? (setStatus(`Updated service #${data.id}`), refreshData()) : setStatus(`Error: ${formatError(data.detail)}`, true);
}

async function deleteService(serviceId) {
    if (!confirm(`Delete service #${serviceId}?`)) return;
    const res = await fetch(`/catalog/services/${serviceId}`, { method: "DELETE", headers: authHeaders() });
    const data = await res.json();
    res.ok ? (setStatus(data.detail), refreshData()) : setStatus(`Error: ${formatError(data.detail)}`, true);
}

async function deleteOrder(orderId) {
    if (!confirm(`Delete work order #${orderId}?`)) return;
    const res = await fetch(`/orders/${orderId}`, { method: "DELETE", headers: authHeaders() });
    const data = await res.json();
    res.ok ? (setStatus(data.detail), refreshData()) : setStatus(`Error: ${formatError(data.detail)}`, true);
}

async function createVehicle() {
    const res = await fetch("/vehicles/", {
        method: "POST",
        headers: authHeaders(),
        body: JSON.stringify({
            vin: document.getElementById("vehVin").value,
            model: document.getElementById("vehModel").value,
            year: parseInt(document.getElementById("vehYear").value, 10)
        })
    });
    const data = await res.json();
    res.ok ? (setStatus(`Added vehicle #${data.id}`), refreshData()) : setStatus(`Error: ${formatError(data.detail)}`, true);
}

async function createOrder() {
    const res = await fetch("/orders/", {
        method: "POST",
        headers: authHeaders(),
        body: JSON.stringify({
            vehicle_id: parseInt(document.getElementById("clientVehicleSelect").value, 10),
            notes: document.getElementById("orderNotes").value
        })
    });
    const data = await res.json();
    res.ok ? (setStatus(`Created Work Order #${data.id}`), refreshData()) : setStatus(`Error: ${formatError(data.detail)}`, true);
}

async function assignMechanic() {
    const orderId = document.getElementById("adminOrderId").value;
    const res = await fetch(`/orders/${orderId}/assign`, {
        method: "PATCH",
        headers: authHeaders(),
        body: JSON.stringify({ mechanic_id: parseInt(document.getElementById("mechanicSelect").value, 10) })
    });
    const data = await res.json();
    res.ok ? (setStatus(`Assigned mechanic to Order #${data.id}`), refreshData()) : setStatus(`Error: ${formatError(data.detail)}`, true);
}

async function attachService() {
    const orderId = document.getElementById("mechOrderId").value;
    const res = await fetch(`/orders/${orderId}/services`, {
        method: "POST",
        headers: authHeaders(),
        body: JSON.stringify({ service_id: parseInt(document.getElementById("serviceSelect").value, 10), quantity: 1 })
    });
    const data = await res.json();
    res.ok ? (setStatus(`Service logged! New total: $${Number(data.total_cost).toFixed(2)}`), refreshData()) : setStatus(`Error: ${formatError(data.detail)}`, true);
}

async function attachPart() {
    const orderId = document.getElementById("mechOrderId").value;
    const res = await fetch(`/orders/${orderId}/parts`, {
        method: "POST",
        headers: authHeaders(),
        body: JSON.stringify({
            part_id: parseInt(document.getElementById("partSelect").value, 10),
            quantity: parseInt(document.getElementById("partQty").value, 10)
        })
    });
    const data = await res.json();
    res.ok ? (setStatus(`Part deducted & added! New total: $${Number(data.total_cost).toFixed(2)}`), refreshData()) : setStatus(`Error: ${formatError(data.detail)}`, true);
}

async function updateOrderStatus() {
    const orderId = document.getElementById("mechOrderId").value;
    const res = await fetch(`/orders/${orderId}/status`, {
        method: "PATCH",
        headers: authHeaders(),
        body: JSON.stringify({ status: document.getElementById("mechStatusSelect").value })
    });
    const data = await res.json();
    res.ok ? (setStatus(`Order #${data.id} marked as ${data.status}`), refreshData()) : setStatus(`Error: ${formatError(data.detail)}`, true);
}

async function createPart() {
    const res = await fetch("/catalog/parts", {
        method: "POST",
        headers: authHeaders(),
        body: JSON.stringify({
            part_code: document.getElementById("newPartCode").value,
            name: document.getElementById("newPartName").value,
            price: parseFloat(document.getElementById("newPartPrice").value),
            stock_quantity: parseInt(document.getElementById("newPartStock").value, 10)
        })
    });
    const data = await res.json();
    res.ok ? (setStatus(`Added part ${data.part_code} to inventory`), refreshData()) : setStatus(`Error: ${formatError(data.detail)}`, true);
}

async function createService() {
    const res = await fetch("/catalog/services", {
        method: "POST",
        headers: authHeaders(),
        body: JSON.stringify({
            title: document.getElementById("newSrvTitle").value,
            category_id: parseInt(document.getElementById("newSrvCatId").value, 10),
            base_price: parseFloat(document.getElementById("newSrvPrice").value)
        })
    });
    const data = await res.json();
    res.ok ? (setStatus(`Added service #${data.id}: ${data.title}`), refreshData()) : setStatus(`Error: ${formatError(data.detail)}`, true);
}