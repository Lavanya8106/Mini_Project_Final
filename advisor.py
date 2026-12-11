"""
Smart Electricity Advisor - calculation and advice logic.
Change the numbers below to adjust the whole system.
"""

ELECTRICITY_RATE = 6        # Rs per kWh (sample rate)
DAYS_IN_MONTH = 30
ROOM_LIMIT_KWH = 5          # a room above this per day is "High Usage"
MONTHLY_BUDGET = 1500       # alert if estimated monthly bill crosses this (Rs)


def calculate_energy(power, hours, status):
    """Energy in kWh per day = (Watts x Hours) / 1000. OFF appliances use 0."""
    if status == "OFF":
        return 0
    return (power * hours) / 1000


def get_recommendations(appliances, total_energy):
    tips = []

    for a in appliances:
        if a["status"] != "ON":
            continue

        name = a["name"].lower()
        words = name.split()
        energy = a["energy"]
        monthly_cost = energy * DAYS_IN_MONTH * ELECTRICITY_RATE

        # Rule 1: Air conditioner used for long hours
        if ("ac" in words or "air conditioner" in name) and a["hours"] > 8:
            saved = (a["power"] * 2 / 1000) * DAYS_IN_MONTH * ELECTRICITY_RATE
            tips.append(
                f"{a['name']} in {a['room']} runs {a['hours']:g} hours a day. "
                f"Set it to 24-26°C and cut 2 hours of use to save about Rs {saved:.0f} per month."
            )

        # Rule 2: Old-style lights -> LED
        elif any(k in name for k in ("tube", "bulb", "lamp", "light")) and a["power"] >= 20:
            saved = monthly_cost * 0.5
            tips.append(
                f"Replace {a['name']} ({a['power']:g} W) in {a['room']} with an LED. "
                f"LEDs use about 50% less power, saving roughly Rs {saved:.0f} per month."
            )

        # Rule 3: Computers left on for long hours
        elif "computer" in name and a["hours"] > 6:
            tips.append(
                f"{a['name']} in {a['room']} runs {a['hours']:g} hours a day. "
                f"Enable sleep mode or shut it down when idle."
            )

        # Rule 4: Any other appliance running very long
        elif a["hours"] >= 10:
            tips.append(
                f"{a['name']} in {a['room']} runs {a['hours']:g} hours a day. "
                f"Switch it off when the room is empty."
            )

    # Rule 5: Highest consumer
    if total_energy > 0:
        top = max(appliances, key=lambda x: x["energy"])
        share = top["energy"] / total_energy * 100
        tips.append(
            f"{top['name']} in {top['room']} is your biggest consumer "
            f"({share:.0f}% of total usage). Focus on this first."
        )

    if not tips:
        tips.append("Great job! No wasteful usage detected right now.")

    return tips


def get_alerts(rooms, monthly_bill):
    alerts = []

    for r in rooms:
        if r["status"] == "High Usage":
            alerts.append(
                f"{r['name']} is using {r['energy']:.2f} kWh per day, "
                f"above the limit of {ROOM_LIMIT_KWH} kWh."
            )

    if monthly_bill > MONTHLY_BUDGET:
        alerts.append(
            f"Estimated monthly bill (Rs {monthly_bill:.0f}) is above your "
            f"budget of Rs {MONTHLY_BUDGET}."
        )

    return alerts


def forecast_advice(predicted, recent_avg):
    """Advice based on the model's next-hour prediction vs. the recent average."""
    if predicted > recent_avg * 1.2:
        return ("high", f"High usage is predicted for the next hour ({predicted:.2f} kW). "
                        "Avoid running heavy appliances (AC, iron, washing machine, heaters) right now.")
    if predicted < recent_avg * 0.8:
        return ("low", f"Low usage is predicted for the next hour ({predicted:.2f} kW). "
                       "Good time to run heavy appliances.")
    return ("normal", f"Usage is expected to stay normal ({predicted:.2f} kW) in the next hour.")


def analyze(rooms, appliances, forecast=None):
    """Takes lists of rooms and appliances, returns everything the dashboard shows.
    forecast (optional) is the live model prediction dict from app.py."""
    for a in appliances:
        a["energy"] = round(calculate_energy(a["power"], a["hours"], a["status"]), 2)

    total_energy = sum(a["energy"] for a in appliances)

    for r in rooms:
        r["energy"] = round(sum(a["energy"] for a in appliances if a["room"] == r["name"]), 2)
        r["status"] = "High Usage" if r["energy"] > ROOM_LIMIT_KWH else "Normal"

    daily_bill = total_energy * ELECTRICITY_RATE
    monthly_bill = daily_bill * DAYS_IN_MONTH

    recommendations = get_recommendations(appliances, total_energy)
    if forecast and forecast["level"] == "high":
        recommendations.insert(0, forecast["advice"])

    return {
        "total_energy": round(total_energy, 2),
        "daily_bill": round(daily_bill, 2),
        "monthly_bill": round(monthly_bill, 2),
        "active_appliances": sum(1 for a in appliances if a["status"] == "ON"),
        "total_appliances": len(appliances),
        "rooms": rooms,
        "appliances": appliances,
        "alerts": get_alerts(rooms, monthly_bill),
        "recommendations": recommendations,
    }