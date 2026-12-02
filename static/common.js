function getSession() {
    return {
        token: localStorage.getItem("token") || "",
        role: localStorage.getItem("role") || "",
        fullName: localStorage.getItem("full_name") || ""
    };
}

function authHeaders() {
    const { token } = getSession();
    return {
        "Content-Type": "application/json",
        "Authorization": `Bearer ${token}`
    };
}

function escapeHtml(value) {
    return String(value ?? "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#39;");
}

function formatError(detail) {
    if (!detail) return "Unexpected error";
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail)) {
        return detail.map(e => `${e.loc.slice(-1)[0]}: ${e.msg}`).join("; ");
    }
    return JSON.stringify(detail);
}

function setStatus(msg, isError = false) {
    const box = document.getElementById("statusBox");
    if (!box) return;
    box.style.background = isError ? "#fee2e2" : "#dcfce7";
    box.style.color = isError ? "#991b1b" : "#166534";
    box.style.borderColor = isError ? "#fca5a5" : "#86efac";
    box.innerText = msg;
}

function logout() {
    localStorage.clear();
    window.location.href = "/";
}

function updateOrderKPIs(orders) {
    document.getElementById("kpiOrders").innerText = orders.length;
    document.getElementById("kpiInProgress").innerText = orders.filter(o => o.status === "In Progress").length;
    document.getElementById("kpiCompleted").innerText = orders.filter(o => o.status === "Completed").length;
    const totalVal = orders.reduce((acc, o) => acc + Number(o.total_cost || 0), 0);
    document.getElementById("kpiRevenue").innerText = `$${totalVal.toFixed(2)}`;
}