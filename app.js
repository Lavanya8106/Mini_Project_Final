// ==========================================
// SMART ELECTRICITY USAGE ADVISOR
// Front end - talks to the Flask backend
// ==========================================


// 1. Helper: send a request to the backend
async function api(url, method = "GET", body = null) {

    const options = {
        method: method,
        headers: { "Content-Type": "application/json" }
    };

    if (body) {
        options.body = JSON.stringify(body);
    }

    const response = await fetch(url, options);
    const data = await response.json();

    if (!response.ok) {
        throw new Error(data.error || "Something went wrong");
    }

    return data;
}


// 2. Helper: create a table cell
function makeCell(text) {
    const cell = document.createElement("td");
    cell.textContent = text;
    return cell;
}


// 3. Helper: create a status badge
function makeBadge(text, cssClass) {
    const badge = document.createElement("span");
    badge.className = "status " + cssClass;
    badge.textContent = text;
    return badge;
}


// 4. Display current date
function displayDate() {
    document.getElementById("currentDate").textContent =
        new Date().toLocaleDateString("en-IN", {
            day: "numeric",
            month: "long",
            year: "numeric"
        });
}


// 5. Load everything from the backend and redraw the page
async function loadDashboard() {

    try {
        const data = await api("/api/summary");

        showCards(data);
        showBilling(data);
        showChart(data.rooms);
        showMessages("alertList", data.alerts, "alert", "No alerts. Everything looks fine!");
        showMessages("recommendationList", data.recommendations, "recommendation");
        showRooms(data.rooms);
        showAppliances(data.appliances);
        fillRoomDropdown(data.rooms);

    } catch (error) {
        alert("Could not load data. Is the Flask server running?");
        console.error(error);
    }
}


// 6. Summary cards
function showCards(data) {

    document.getElementById("totalEnergy").textContent =
        data.total_energy.toFixed(2) + " kWh";

    document.getElementById("totalBill").textContent =
        "₹ " + data.daily_bill.toFixed(2);

    document.getElementById("monthlyBill").textContent =
        "₹ " + data.monthly_bill.toFixed(0);

    document.getElementById("activeAppliances").textContent =
        data.active_appliances;

    document.getElementById("totalAppliances").textContent =
        data.total_appliances;
}


// 7. Bar chart (room-wise consumption)
function showChart(rooms) {

    const chart = document.getElementById("barChart");
    chart.innerHTML = "";

    const maxEnergy = Math.max(...rooms.map(r => r.energy), 0.1);

    rooms.forEach(room => {

        const item = document.createElement("div");
        item.className = "bar-item";

        const value = document.createElement("span");
        value.textContent = room.energy.toFixed(2);

        const bar = document.createElement("div");
        bar.className = "bar";
        bar.style.height = Math.max((room.energy / maxEnergy) * 130, 4) + "px";

        const label = document.createElement("span");
        label.textContent = room.name;

        item.appendChild(value);
        item.appendChild(bar);
        item.appendChild(label);
        chart.appendChild(item);
    });
}


// 8. Alerts and recommendations
function showMessages(containerId, messages, cssClass, emptyText) {

    const container = document.getElementById(containerId);
    container.innerHTML = "";

    if (messages.length === 0 && emptyText) {
        messages = [emptyText];
        cssClass = "recommendation";
    }

    messages.forEach(text => {
        const box = document.createElement("div");
        box.className = cssClass;
        box.textContent = text;
        container.appendChild(box);
    });
}


// 9. Room table
function showRooms(rooms) {

    const table = document.getElementById("roomTableBody");
    table.innerHTML = "";

    rooms.forEach(room => {

        const row = document.createElement("tr");

        row.appendChild(makeCell(room.name));
        row.appendChild(makeCell(room.type));
        row.appendChild(makeCell(room.energy.toFixed(2) + " kWh"));

        const statusCell = document.createElement("td");
        statusCell.appendChild(
            makeBadge(room.status, room.status === "High Usage" ? "high" : "normal")
        );
        row.appendChild(statusCell);

        table.appendChild(row);
    });
}


// 10. Appliance table
function showAppliances(appliances) {

    const table = document.getElementById("applianceTableBody");
    table.innerHTML = "";

    appliances.forEach(appliance => {

        const row = document.createElement("tr");

        row.appendChild(makeCell(appliance.name));
        row.appendChild(makeCell(appliance.room));
        row.appendChild(makeCell(appliance.power + " W"));
        row.appendChild(makeCell(appliance.hours));
        row.appendChild(makeCell(appliance.energy.toFixed(2) + " kWh"));
        row.appendChild(makeCell(appliance.limit_kwh.toFixed(2) + " kWh"));

        const penaltyCell = makeCell(appliance.penalty > 0 ? "₹ " + appliance.penalty.toFixed(2) : "-");
        if (appliance.penalty > 0) penaltyCell.className = "penalty";
        row.appendChild(penaltyCell);

        const statusCell = document.createElement("td");
               statusCell.appendChild(
            makeBadge(
                appliance.status + (appliance.status === "OFF" && appliance.penalty > 0 ? " (Auto)" : ""),
                appliance.status === "ON" ? "normal" : "off"
            )
        );
        row.appendChild(statusCell);

        // Action buttons
        const actionCell = document.createElement("td");

        const toggleBtn = document.createElement("button");
        toggleBtn.className = "btn-small";
        toggleBtn.textContent = appliance.status === "ON" ? "Turn OFF" : "Turn ON";
        toggleBtn.addEventListener("click", () => toggleAppliance(appliance.id));
        
        const editBtn = document.createElement("button");
        editBtn.className = "btn-small";
        editBtn.textContent = "Edit Limit";
        editBtn.addEventListener("click", () => editLimit(appliance.id, appliance.limit_kwh));
        const deleteBtn = document.createElement("button");
        deleteBtn.className = "btn-small btn-danger";
        deleteBtn.textContent = "Delete";
        deleteBtn.addEventListener("click", () => deleteAppliance(appliance.id));

        actionCell.appendChild(toggleBtn);
        actionCell.appendChild(editBtn);
        actionCell.appendChild(deleteBtn);
        row.appendChild(actionCell);

        table.appendChild(row);
    });
}


// 11. Room dropdown inside the appliance form
function fillRoomDropdown(rooms) {

    const dropdown = document.getElementById("applianceRoom");
    const selected = dropdown.value;

    dropdown.innerHTML = "";

    rooms.forEach(room => {
        const option = document.createElement("option");
        option.value = room.name;
        option.textContent = room.name;
        dropdown.appendChild(option);
    });

    if (selected) {
        dropdown.value = selected;
    }
}


// 12. Show / hide forms
function showRoomForm()       { document.getElementById("roomForm").style.display = "block"; }
function hideRoomForm()       { document.getElementById("roomForm").style.display = "none"; }
function showApplianceForm()  { document.getElementById("applianceForm").style.display = "block"; }
function hideApplianceForm()  { document.getElementById("applianceForm").style.display = "none"; }


// 13. Add a room
async function addRoom() {

    const name = document.getElementById("roomName").value.trim();
    const type = document.getElementById("roomType").value;

    try {
        await api("/api/rooms", "POST", { name: name, type: type });

        document.getElementById("roomName").value = "";
        hideRoomForm();
        loadDashboard();

    } catch (error) {
        alert(error.message);
    }
}


// 14. Add an appliance
async function addAppliance() {

    const body = {
        name:   document.getElementById("applianceName").value.trim(),
        room:   document.getElementById("applianceRoom").value,
        power:  document.getElementById("appliancePower").value,
        hours:  document.getElementById("applianceHours").value,
        limit_kwh: document.getElementById("applianceLimit").value,
        status: document.getElementById("applianceStatus").value
    };

    try {
        await api("/api/appliances", "POST", body);

        document.getElementById("applianceName").value = "";
        document.getElementById("appliancePower").value = "";
        document.getElementById("applianceHours").value = "";
        document.getElementById("applianceLimit").value = "";
        hideApplianceForm();
        loadDashboard();

    } catch (error) {
        alert(error.message);
    }
}


// 15. Turn an appliance ON / OFF
async function toggleAppliance(id) {
    try {
        await api("/api/appliances/" + id + "/toggle", "PATCH");
        loadDashboard();
    } catch (error) {
        alert(error.message);
    }
}


// 15b. Edit the daily limit of an appliance
async function editLimit(id, currentLimit) {

    const value = prompt("Enter new daily limit (kWh):", currentLimit);

    if (value === null) {
        return;                 // user pressed Cancel
    }

    try {
        await api("/api/appliances/" + id + "/limit", "PATCH", { limit_kwh: value });
        loadDashboard();
    } catch (error) {
        alert(error.message);
    }
}


// 16. Delete an appliance
async function deleteAppliance(id) {

    if (!confirm("Delete this appliance?")) {
        return;
    }

    try {
        await api("/api/appliances/" + id, "DELETE");
        loadDashboard();
    } catch (error) {
        alert(error.message);
    }
}


// 17. Live usage + model forecast (refreshes by itself)
async function loadLive() {

    try {
        const live = await api("/api/live");
        const forecast = await api("/api/forecast");

        showLiveChart(live.readings);

        const status = document.getElementById("liveStatus");
        const box = document.getElementById("forecastAdvice");
        box.innerHTML = "";

        if (!forecast.available) {
            status.textContent = "Waiting for data";
            status.className = "live-dot";
            const msg = document.createElement("div");
            msg.className = "recommendation";
            msg.textContent = forecast.message;
            box.appendChild(msg);
            return;
        }

        status.textContent = "Live";
        status.className = "live-dot on";

        document.getElementById("liveCurrent").textContent   = forecast.current.toFixed(2) + " kW";
        document.getElementById("livePredicted").textContent = forecast.predicted.toFixed(2) + " kW";
        document.getElementById("liveAverage").textContent   = forecast.average.toFixed(2) + " kW";

        const advice = document.createElement("div");
        advice.className = forecast.level === "high" ? "alert" : "recommendation";
        advice.textContent = forecast.advice;
        box.appendChild(advice);

    } catch (error) {
        console.error(error);      // no popup: this runs every few seconds
    }
}


// 18. Live bar chart (last readings)
function showLiveChart(readings) {

    const chart = document.getElementById("liveChart");
    chart.innerHTML = "";

    if (readings.length === 0) {
        return;
    }

    const maxValue = Math.max(...readings.map(r => r.power_kw), 0.1);

    readings.forEach(r => {
        const item = document.createElement("div");
        item.className = "bar-item";

        const value = document.createElement("span");
        value.textContent = r.power_kw.toFixed(1);

        const bar = document.createElement("div");
        bar.className = "bar";
        bar.style.height = Math.max((r.power_kw / maxValue) * 130, 4) + "px";

        const label = document.createElement("span");
        label.textContent = r.ts.slice(11, 19);

        item.appendChild(value);
        item.appendChild(bar);
        item.appendChild(label);
        chart.appendChild(item);
    });
}


// 19. Top navigation: show one page at a time
function showPage() {

    const wanted = (location.hash || "#dashboard").slice(1);
    const pages = document.querySelectorAll(".page");

    // If the hash doesn't match any page, fall back to the dashboard
    const exists = Array.from(pages).some(p => p.id === wanted);
    const current = exists ? wanted : "dashboard";

    pages.forEach(page => {
        page.classList.toggle("active", page.id === current);
    });

    document.querySelectorAll(".topnav a").forEach(link => {
        link.classList.toggle("active", link.getAttribute("href") === "#" + current);
    });

    // close the mobile menu after choosing a page
    document.getElementById("topNav").classList.remove("open");

    window.scrollTo(0, 0);
}

function setupNav() {

    document.getElementById("navToggle").addEventListener("click", function () {
        document.getElementById("topNav").classList.toggle("open");
    });

    window.addEventListener("hashchange", showPage);
    showPage();
}

// 19b. Greeting based on the time of day
function showGreeting() {
    const hour = new Date().getHours();
    let text = "Good Evening";

    if (hour < 12) {
        text = "Good Morning";
    } else if (hour < 17) {
        text = "Good Afternoon";
    }

    document.getElementById("greeting").textContent = text + ", welcome to Energy Advisor";
}
// 20. Start when page opens
document.addEventListener("DOMContentLoaded", function () {
    setupNav();
    displayDate();
    showGreeting();
    loadDashboard();
    loadLive();
    setInterval(loadLive, 5000);        // live section every 5 seconds
    setInterval(loadDashboard, 30000);  // whole dashboard (incl. advice) every 30 seconds
});
// 6b. Billing Info: estimated bill card
function showBilling(data) {

    const dailyKwh  = data.total_energy;
    const dailyBill = data.daily_bill;
    const rate      = dailyKwh > 0 ? data.energy_bill / dailyKwh : 6;

    const cycleDays = 30;
    const today     = new Date();
    const day       = Math.min(today.getDate(), cycleDays);
    const pct       = Math.round((day / cycleDays) * 100);

    const unitsMonth = dailyKwh * cycleDays;
    const unitsSoFar = dailyKwh * day;
    const billSoFar  = dailyBill * day;

    const money  = n => "₹ " + n.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    const money0 = n => "₹ " + Math.round(n).toLocaleString("en-IN");
    const kwh    = n => (+n.toFixed(1)) + " kWh";
    const set    = (id, text) => { document.getElementById(id).textContent = text; };

    set("estChip", today.toLocaleDateString("en-IN", { month: "long", year: "numeric" }) + " · 30-day cycle");
    set("estProjected", money0(data.monthly_bill));
    set("estSub", "for " + kwh(unitsMonth) + " at ₹" + rate.toFixed(2) + " per unit");
    set("estDay", "Day " + day + " of " + cycleDays);
    set("estPct", pct + "% of cycle");
    document.getElementById("estBar").style.width = pct + "%";

    set("estKwh", kwh(unitsSoFar));
    set("estSoFar", money(billSoFar));
    set("estRate", "₹ " + rate.toFixed(2) + " / kWh");
    set("estDailyKwh", dailyKwh.toFixed(2) + " kWh");
    set("estDailyBill", money(dailyBill));
    set("estPenalty", money(data.penalty));
    set("estUnits", kwh(unitsMonth));
    set("estTotal", money0(data.monthly_bill));
}