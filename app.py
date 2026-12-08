"""
Khana Tracker - a simple calorie tracker for Pakistani meals.
Built with Streamlit. Optional AI features use a free Groq model.

Data is saved in data.json next to this file.
"""

import json
import os
import uuid
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import streamlit as st

st.set_page_config(page_title="Khana Tracker", page_icon="🍛", layout="centered")

# --------------------------------------------------------------------------
# 1. SETTINGS
# --------------------------------------------------------------------------
DATA_FILE = Path(__file__).parent / "data.json"
MEALS = ["Breakfast", "Lunch", "Dinner", "Snacks"]
MEAL_ICONS = {"Breakfast": "🌅", "Lunch": "☀️", "Dinner": "🌙", "Snacks": "🍎"}
MEAL_SHARE = {"Breakfast": 0.25, "Lunch": 0.35, "Dinner": 0.30, "Snacks": 0.10}

# Mifflin-St Jeor activity factors
ACTIVITY = {
    "Sedentary (desk job, little exercise)": 1.2,
    "Lightly active (exercise 1-3 days a week)": 1.375,
    "Moderately active (exercise 3-5 days a week)": 1.55,
    "Very active (hard exercise 6-7 days a week)": 1.725,
}

# Goal -> daily calorie change. 7,700 kcal is roughly 1 kg of body weight.
GOALS = {
    "Maintain my weight": 0,
    "Gradual loss (about 0.35 kg per week)": -400,
    "Gradual gain (about 0.25 kg per week)": 300,
}

MIN_KCAL = {"Female": 1200, "Male": 1500}  # never recommend less than this
MACRO_SPLIT = {"protein": 0.20, "carbs": 0.50, "fat": 0.30}  # share of calories

UNDER_18_MSG = (
    "Calorie targets are not provided for people under 18, because growing "
    "bodies have different needs. Please talk to a doctor or a registered "
    "dietitian who can guide you safely. 💚"
)
PREGNANT_MSG = (
    "Calorie targets are not provided during pregnancy or breastfeeding, "
    "because needs change a lot. Please ask your doctor or a registered "
    "dietitian for advice made for you. 💚"
)

# --------------------------------------------------------------------------
# 2. FOOD DATABASE  (per ONE portion)
# name, portion, grams, protein g, carbs g, fat g
# Calories are worked out as 4 x protein + 4 x carbs + 9 x fat, so every
# number can be explained. Home cooking varies, so values are approximate.
# --------------------------------------------------------------------------
_FOODS = [
    ("Roti (wheat chapati)", "1 medium roti", 40, 3.5, 21, 0.8),
    ("Paratha (plain)", "1 medium paratha", 80, 5, 30, 12),
    ("Aloo paratha", "1 paratha", 130, 6, 38, 12),
    ("Naan", "1 naan", 90, 8, 45, 4),
    ("Puri", "1 puri", 35, 2, 14, 7),
    ("Bread (white slice)", "1 slice", 30, 3, 14, 1),
    ("Chawal (boiled rice)", "1 cup cooked", 160, 3.5, 45, 0.4),
    ("Pulao", "1 cup", 200, 6, 38, 8),
    ("Chicken biryani", "1 plate", 300, 22, 60, 22),
    ("Khichdi", "1 plate", 250, 9, 42, 7),
    ("Daal masoor / moong", "1 katori (bowl)", 200, 9, 20, 5),
    ("Daal chana", "1 katori", 200, 10, 24, 7),
    ("Daal maash", "1 katori", 200, 10, 18, 8),
    ("Chana masala", "1 katori", 150, 9, 25, 8),
    ("Rajma", "1 katori", 150, 8, 20, 4),
    ("Aloo tarkari", "1 katori", 150, 3, 20, 7),
    ("Mixed sabzi", "1 katori", 150, 3, 12, 7),
    ("Bhindi", "1 katori", 150, 3, 9, 8),
    ("Palak paneer", "1 katori", 150, 9, 7, 15),
    ("Chicken salan", "1 serving (2 pieces + gravy)", 200, 22, 6, 16),
    ("Chicken karahi", "1 serving", 200, 24, 6, 20),
    ("Beef / mutton salan", "1 serving", 200, 20, 6, 24),
    ("Qeema", "1 katori", 150, 20, 5, 18),
    ("Nihari", "1 bowl", 250, 22, 8, 28),
    ("Haleem", "1 bowl", 250, 16, 24, 12),
    ("Seekh kabab", "1 piece", 60, 9, 2, 8),
    ("Chapli kabab", "1 piece", 90, 13, 5, 16),
    ("Chicken tikka", "2 pieces", 100, 25, 2, 6),
    ("Chicken breast (grilled)", "1 piece", 100, 31, 0, 4),
    ("Egg (boiled)", "1 large egg", 50, 6.3, 0.6, 5.3),
    ("Omelette", "1 egg, 1 tsp oil", 60, 6, 1, 9),
    ("Dahi (yoghurt)", "1 katori", 150, 5, 7, 5),
    ("Raita", "1 katori", 100, 3, 5, 3),
    ("Lassi (sweet)", "1 glass", 250, 6, 30, 6),
    ("Lassi (salted)", "1 glass", 250, 6, 9, 5),
    ("Doodh (full-cream milk)", "1 glass", 240, 8, 12, 8),
    ("Chai (with milk, 1 tsp sugar)", "1 cup", 150, 2.5, 9, 3),
    ("Chai (with milk, no sugar)", "1 cup", 150, 2.5, 4, 3),
    ("Green tea (no sugar)", "1 cup", 240, 0, 0, 0),
    ("Cold drink", "1 can (330 ml)", 330, 0, 35, 0),
    ("Banana", "1 medium", 118, 1.3, 24, 0.4),
    ("Apple", "1 medium", 180, 0.5, 22, 0.3),
    ("Mango", "1 medium", 200, 1.5, 30, 0.8),
    ("Khajoor (dates)", "2 dates", 16, 0.4, 12, 0),
    ("Badam (almonds)", "10 almonds", 12, 2.5, 2.5, 6),
    ("Samosa (aloo)", "1 piece", 60, 3, 18, 10),
    ("Pakora", "4 pieces", 60, 4, 14, 11),
    ("Chana chaat", "1 plate", 150, 8, 28, 5),
    ("Bun kabab", "1 burger", 150, 18, 35, 18),
    ("Kheer", "1 katori", 150, 5, 30, 6),
    ("Gulab jamun", "1 piece", 40, 2, 20, 5),
    ("Desi ghee", "1 teaspoon", 5, 0, 0, 5),
    ("Cooking oil", "1 teaspoon", 5, 0, 0, 5),
    ("Butter", "1 teaspoon", 5, 0, 0, 4),
    ("Sugar", "1 teaspoon", 4, 0, 4, 0),
]


def _make_food(name, portion, grams, protein, carbs, fat):
    return {
        "name": name,
        "portion": portion,
        "grams": grams,
        "kcal": round(4 * protein + 4 * carbs + 9 * fat),
        "protein": protein,
        "carbs": carbs,
        "fat": fat,
    }


BUILTIN_FOODS = [_make_food(*row) for row in _FOODS]

# --------------------------------------------------------------------------
# 3. SAVING AND LOADING DATA
# --------------------------------------------------------------------------


def new_data():
    return {"profile": None, "log": {}, "custom_foods": []}


def load_data():
    try:
        saved = json.loads(DATA_FILE.read_text(encoding="utf-8"))
        return {**new_data(), **saved}
    except (FileNotFoundError, json.JSONDecodeError):
        return new_data()


def save_data():
    tmp = DATA_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(st.session_state.data, indent=2), encoding="utf-8")
    tmp.replace(DATA_FILE)  # safe replace, so the file is never half-written


def all_foods():
    """Built-in foods plus the user's own foods, as {name: food}."""
    foods = {f["name"]: f for f in BUILTIN_FOODS}
    for f in st.session_state.data["custom_foods"]:
        foods[f["name"]] = f
    return dict(sorted(foods.items(), key=lambda kv: kv[0].lower()))


# --------------------------------------------------------------------------
# 4. CALCULATIONS
# --------------------------------------------------------------------------


def safety_block(p):
    """Return a message if we must NOT give a target, otherwise None."""
    if p["age"] < 18:
        return UNDER_18_MSG
    if p["sex"] == "Female" and p.get("pregnant"):
        return PREGNANT_MSG
    return None


def calc_target(p):
    """Mifflin-St Jeor + activity factor + goal. Every step is rounded so the
    numbers shown on screen add up exactly."""
    w, h, a = p["weight_kg"], p["height_cm"], p["age"]
    sex_constant = 5 if p["sex"] == "Male" else -161
    bmr = round(10 * w + 6.25 * h - 5 * a + sex_constant)
    factor = ACTIVITY[p["activity"]]
    tdee = round(bmr * factor)

    adjust = GOALS[p["goal"]]
    notes = []
    bmi = w / (h / 100) ** 2
    if adjust < 0 and bmi < 18.5:
        adjust = 0
        notes.append(
            "Your weight is already on the lower side for your height, so we "
            "set your target to maintenance. Please check with a doctor or "
            "dietitian before aiming to lose weight."
        )
    before_floor = tdee + adjust

    minimum = MIN_KCAL[p["sex"]]
    target = max(before_floor, minimum)
    if target > before_floor:
        notes.append(
            f"To keep you nourished, we never go below {minimum} kcal a day, "
            f"so your target was raised from {before_floor} to {target} kcal."
        )

    return {
        "bmr": bmr, "factor": factor, "tdee": tdee, "adjust": adjust,
        "before_floor": before_floor, "minimum": minimum, "target": target,
        "protein_g": round(target * MACRO_SPLIT["protein"] / 4),
        "carbs_g": round(target * MACRO_SPLIT["carbs"] / 4),
        "fat_g": round(target * MACRO_SPLIT["fat"] / 9),
        "notes": notes,
    }


def show_calculation(p):
    c = calc_target(p)
    const = "+ 5" if p["sex"] == "Male" else "- 161"
    st.markdown(
        f"**Step 1 - Resting energy (BMR), Mifflin-St Jeor**  \n"
        f"10 x {p['weight_kg']:g} kg + 6.25 x {p['height_cm']:.0f} cm "
        f"- 5 x {p['age']} years {const} = **{c['bmr']} kcal**"
    )
    st.markdown(
        f"**Step 2 - Daily energy with activity**  \n"
        f"{c['bmr']} x {c['factor']} = **{c['tdee']} kcal**"
    )
    sign = "+" if c["adjust"] >= 0 else "-"
    st.markdown(
        f"**Step 3 - Your goal**  \n"
        f"{c['tdee']} {sign} {abs(c['adjust'])} = **{c['before_floor']} kcal**"
    )
    st.markdown(
        f"**Step 4 - Safety minimum ({p['sex']}: {c['minimum']} kcal)**  \n"
        f"Your daily target = **{c['target']} kcal**"
    )
    st.markdown(
        f"**Macro goals** (20% protein, 50% carbs, 30% fat)  \n"
        f"Protein {c['protein_g']} g · Carbs {c['carbs_g']} g · Fat {c['fat_g']} g  \n"
        f"<small>Protein and carbs have 4 kcal per gram, fat has 9.</small>",
        unsafe_allow_html=True,
    )
    for note in c["notes"]:
        st.info(note)


def totals(entries):
    return {k: sum(e[k] * e["qty"] for e in entries)
            for k in ("kcal", "protein", "carbs", "fat")}


def ready_profile():
    """Return the profile if we may show targets, else show a message."""
    p = st.session_state.data["profile"]
    if not p:
        st.info("Welcome! 👋 Please fill in the **Profile** tab first.")
        return None
    blocked = safety_block(p)
    if blocked:
        st.warning(blocked)
        return None
    return p


# --------------------------------------------------------------------------
# 5. GROQ (free AI model)
# --------------------------------------------------------------------------


def secret(name, default=None):
    try:
        return st.secrets[name]
    except Exception:
        return os.environ.get(name, default)


def ask_groq(system, user):
    """Ask Groq for a JSON answer. Raises an error if anything goes wrong."""
    key = secret("GROQ_API_KEY")
    if not key:
        raise RuntimeError("No GROQ_API_KEY found.")
    from groq import Groq

    reply = Groq(api_key=key).chat.completions.create(
        model=secret("GROQ_MODEL", "llama-3.1-8b-instant"),
        messages=[{"role": "system", "content": system},
                  {"role": "user", "content": user}],
        response_format={"type": "json_object"},
        temperature=0.3,
        max_tokens=900,
    )
    return json.loads(reply.choices[0].message.content)


AI_ERROR = ("The AI helper is not available right now (the key may be missing "
            "or the free limit reached). Please try again later.")

# --------------------------------------------------------------------------
# 6. LOG ACTIONS (small functions used by buttons)
# --------------------------------------------------------------------------


def make_entry(meal, food, qty):
    return {"id": uuid.uuid4().hex[:8], "meal": meal, "food": food["name"],
            "portion": food["portion"], "qty": qty, "kcal": food["kcal"],
            "protein": food["protein"], "carbs": food["carbs"], "fat": food["fat"]}


def start_edit(entry_id):
    st.session_state.editing = entry_id


def delete_entry(day, entry_id):
    log = st.session_state.data["log"]
    log[day] = [e for e in log.get(day, []) if e["id"] != entry_id]
    if not log[day]:
        del log[day]
    st.session_state.editing = None
    save_data()


def add_idea_to_log(idx):
    idea = st.session_state.ideas[idx]
    day = date.today().isoformat()
    entries = st.session_state.data["log"].setdefault(day, [])
    for item in idea["items"]:
        entries.append(make_entry(idea["meal"], item["food"], item["qty"]))
    save_data()
    st.toast("Added to today's log ✅")


# --------------------------------------------------------------------------
# 7. PAGES
# --------------------------------------------------------------------------


def page_dashboard():
    p = ready_profile()
    if not p:
        return
    data = st.session_state.data
    c = calc_target(p)
    today = date.today()
    tot = totals(data["log"].get(today.isoformat(), []))
    eaten, target = round(tot["kcal"]), c["target"]
    left = target - eaten

    st.subheader(f"Today · {today:%A, %d %B}")
    col1, col2, col3 = st.columns(3)
    col1.metric("Daily target", f"{target} kcal")
    col2.metric("Eaten", f"{eaten} kcal")
    if left >= 0:
        col3.metric("Remaining", f"{left} kcal")
    else:
        col3.metric("Above target by", f"{-left} kcal")
    st.progress(min(eaten / target, 1.0))
    if left < 0:
        st.caption("That happens on some days, and it is okay. "
                   "Tomorrow is a fresh start. 💚")

    st.subheader("Macros")
    goals = [("Protein", "protein", c["protein_g"]),
             ("Carbs", "carbs", c["carbs_g"]),
             ("Fat", "fat", c["fat_g"])]
    for col, (label, key, goal) in zip(st.columns(3), goals):
        col.metric(label, f"{round(tot[key])} / {goal} g")
        col.progress(min(tot[key] / goal, 1.0))

    st.subheader("Last 7 days")
    days = [today - timedelta(days=i) for i in range(6, -1, -1)]
    kcals = [round(totals(data["log"].get(d.isoformat(), []))["kcal"]) for d in days]
    chart = pd.DataFrame({"Day": [d.strftime("%a %d") for d in days],
                          "Calories": kcals})
    st.bar_chart(chart, x="Day", y="Calories", sort=False)
    logged = [k for k in kcals if k > 0]
    if logged:
        st.caption(f"Daily target: {target} kcal · Your average on days you "
                   f"logged: {round(sum(logged) / len(logged))} kcal")
    else:
        st.caption("Your chart will fill up as you log meals. 🌱")

    with st.expander("How is my target calculated?"):
        show_calculation(p)


def page_log():
    p = ready_profile()
    if not p:
        return
    data = st.session_state.data
    foods = all_foods()
    day = st.date_input("Date", value=date.today(), max_value=date.today()).isoformat()
    entries = data["log"].get(day, [])

    # --- add / edit form
    editing = st.session_state.get("editing")
    current = next((e for e in entries if e["id"] == editing), None)
    if current is None:
        editing = None
    st.subheader("✏️ Edit food" if current else "➕ Add food")

    def label(name):
        f = foods[name]
        return f"{name} - {f['portion']} · {round(f['kcal'])} kcal"

    names = list(foods)
    with st.form(f"entry_form_{editing}", clear_on_submit=True):
        meal = st.selectbox("Meal", MEALS,
                            index=MEALS.index(current["meal"]) if current else 0)
        default_food = (names.index(current["food"])
                        if current and current["food"] in foods else None)
        food_name = st.selectbox("Food (type to search)", names, index=default_food,
                                 format_func=label, placeholder="Search a food...")
        qty = st.number_input("How many portions?", 0.25, 20.0,
                              float(current["qty"]) if current else 1.0, step=0.25)
        b1, b2 = st.columns(2)
        save = b1.form_submit_button("Save changes" if current else "➕ Add to log")
        cancel = b2.form_submit_button("Cancel") if current else False

    if cancel:
        st.session_state.editing = None
        st.rerun()
    if save:
        if food_name is None:
            st.warning("Please choose a food first.")
        else:
            new = make_entry(meal, foods[food_name], qty)
            if current:
                new["id"] = current["id"]
                entries[entries.index(current)] = new
            else:
                data["log"].setdefault(day, []).append(new)
            st.session_state.editing = None
            save_data()
            st.toast("Saved ✅")
            st.rerun()

    # --- the day's meals
    st.divider()
    for meal in MEALS:
        meal_entries = [e for e in entries if e["meal"] == meal]
        kcal = round(totals(meal_entries)["kcal"])
        st.subheader(f"{MEAL_ICONS[meal]} {meal} · {kcal} kcal")
        if not meal_entries:
            st.caption("Nothing logged yet.")
        for e in meal_entries:
            with st.container(border=True):
                t = {k: e[k] * e["qty"] for k in ("kcal", "protein", "carbs", "fat")}
                st.markdown(
                    f"**{e['food']}** - {e['qty']:g} x {e['portion']} · "
                    f"**{round(t['kcal'])} kcal**  \n"
                    f"Protein {t['protein']:.0f} g · Carbs {t['carbs']:.0f} g · "
                    f"Fat {t['fat']:.0f} g"
                )
                c1, c2 = st.columns(2)
                c1.button("✏️ Edit", key=f"edit_{e['id']}",
                          on_click=start_edit, args=(e["id"],))
                c2.button("🗑️ Delete", key=f"del_{e['id']}",
                          on_click=delete_entry, args=(day, e["id"]))
    st.markdown(f"### Total for this day: {round(totals(entries)['kcal'])} kcal")


def page_foods():
    s = st.session_state
    data = s.data
    foods = all_foods()

    st.subheader("Food list")
    search = st.text_input("Search", placeholder="e.g. daal, roti, chai")
    rows = [{"Food": f["name"], "Portion": f["portion"], "Grams": f["grams"],
             "Calories": f["kcal"], "Protein (g)": f["protein"],
             "Carbs (g)": f["carbs"], "Fat (g)": f["fat"],
             "Type": "Yours" if f in data["custom_foods"] else "Built-in"}
            for f in foods.values() if search.lower() in f["name"].lower()]
    st.dataframe(pd.DataFrame(rows), hide_index=True)
    st.caption("Values are for one portion and are approximate, because home "
               "cooking differs from kitchen to kitchen.")

    # --- custom food form (all values are kept in session_state)
    st.subheader("➕ Add your own food")
    defaults = {"cf_name": "", "cf_portion": "", "cf_grams": 100.0, "cf_kcal": 0.0,
                "cf_protein": 0.0, "cf_carbs": 0.0, "cf_fat": 0.0}
    for k, v in defaults.items():
        s.setdefault(k, v)

    def estimate():
        name, portion = s.cf_name.strip(), s.cf_portion.strip()
        if not name or not portion:
            s.cf_msg = ("warning", "Please type the food name and portion first.")
            return
        try:
            r = ask_groq(
                "You are a nutrition assistant for Pakistani home cooking. "
                "Estimate ONE portion of the food. Reply with JSON only: "
                '{"grams": n, "kcal": n, "protein": n, "carbs": n, "fat": n}',
                f"Food: {name}\nOne portion: {portion}")
            s.cf_grams = min(max(float(r["grams"]), 1.0), 2000.0)
            s.cf_kcal = min(max(float(r["kcal"]), 0.0), 3000.0)
            s.cf_protein = min(max(float(r["protein"]), 0.0), 300.0)
            s.cf_carbs = min(max(float(r["carbs"]), 0.0), 500.0)
            s.cf_fat = min(max(float(r["fat"]), 0.0), 300.0)
            s.cf_msg = ("info", "AI estimate filled in. It is only a guess, so "
                                "please check the numbers before saving.")
        except Exception:
            s.cf_msg = ("error", AI_ERROR + " You can type the values yourself.")

    def save_custom():
        name = s.cf_name.strip()
        if not name or not s.cf_portion.strip():
            s.cf_msg = ("warning", "Please enter a name and a portion.")
        elif s.cf_kcal <= 0:
            s.cf_msg = ("warning", "Calories should be more than 0.")
        elif name.lower() in {n.lower() for n in all_foods()}:
            s.cf_msg = ("warning", "A food with this name already exists.")
        else:
            data["custom_foods"].append({
                "name": name, "portion": s.cf_portion.strip(), "grams": s.cf_grams,
                "kcal": s.cf_kcal, "protein": s.cf_protein,
                "carbs": s.cf_carbs, "fat": s.cf_fat})
            save_data()
            for k, v in defaults.items():
                s[k] = v
            s.cf_msg = ("success", f"Saved '{name}' ✅ You can now find it in the Food Log.")

    def delete_custom(name):
        data["custom_foods"] = [f for f in data["custom_foods"] if f["name"] != name]
        save_data()

    st.text_input("Food name", key="cf_name", placeholder="e.g. Sabzi pulao")
    st.text_input("One portion is...", key="cf_portion", placeholder="e.g. 1 plate")
    st.button("✨ Estimate with AI (optional)", on_click=estimate)
    a, b = st.columns(2)
    a.number_input("Grams", 1.0, 2000.0, step=10.0, key="cf_grams")
    b.number_input("Calories (kcal)", 0.0, 3000.0, step=10.0, key="cf_kcal")
    c, d, e = st.columns(3)
    c.number_input("Protein (g)", 0.0, 300.0, step=1.0, key="cf_protein")
    d.number_input("Carbs (g)", 0.0, 500.0, step=1.0, key="cf_carbs")
    e.number_input("Fat (g)", 0.0, 300.0, step=1.0, key="cf_fat")
    st.button("Save my food", on_click=save_custom)

    if "cf_msg" in s:
        kind, text = s.pop("cf_msg")
        getattr(st, kind)(text)

    if data["custom_foods"]:
        st.subheader("Your foods")
        for f in data["custom_foods"]:
            with st.container(border=True):
                st.markdown(f"**{f['name']}** - {f['portion']} · {round(f['kcal'])} kcal")
                st.button("🗑️ Delete", key=f"delcf_{f['name']}",
                          on_click=delete_custom, args=(f["name"],))


def page_profile():
    data = st.session_state.data
    p = data["profile"] or {}
    st.subheader("Your profile")

    unit = st.radio("Height unit", ["cm", "ft / in"], horizontal=True)
    total_in = p.get("height_cm", 165.0) / 2.54

    with st.form("profile_form"):
        c1, c2 = st.columns(2)
        age = c1.number_input("Age (years)", 5, 100, int(p.get("age", 30)))
        sex = c2.selectbox("Sex (used in the formula)", ["Female", "Male"],
                           index=["Female", "Male"].index(p.get("sex", "Female")))
        if unit == "cm":
            height_cm = st.number_input("Height (cm)", 100.0, 230.0,
                                        float(p.get("height_cm", 165.0)), step=1.0)
        else:
            f1, f2 = st.columns(2)
            feet = f1.number_input("Feet", 3, 7, int(total_in // 12))
            inches = f2.number_input("Inches", 0.0, 11.5, round(total_in % 12, 1), step=0.5)
            height_cm = (feet * 12 + inches) * 2.54
        weight = st.number_input("Weight (kg)", 20.0, 300.0,
                                 float(p.get("weight_kg", 65.0)), step=0.5)
        activity = st.selectbox("Activity level", list(ACTIVITY),
                                index=list(ACTIVITY).index(p.get("activity", list(ACTIVITY)[0])))
        goal = st.selectbox("Goal", list(GOALS),
                            index=list(GOALS).index(p.get("goal", list(GOALS)[0])))
        pregnant = st.checkbox("I am pregnant or breastfeeding",
                               value=p.get("pregnant", False))
        saved = st.form_submit_button("💾 Save profile")

    if saved:
        if not 100 <= height_cm <= 230:
            st.error("Please enter a height between 100 and 230 cm.")
        else:
            data["profile"] = {"age": int(age), "sex": sex,
                               "height_cm": round(height_cm, 1), "weight_kg": weight,
                               "activity": activity, "goal": goal, "pregnant": pregnant}
            save_data()
            st.toast("Profile saved ✅")
            st.rerun()  # refresh the other tabs too

    p = data["profile"]
    if p:
        blocked = safety_block(p)
        st.subheader("Your daily target")
        if blocked:
            st.warning(blocked)
        else:
            show_calculation(p)
            st.caption("This is general information, not medical advice.")


def page_ideas():
    p = ready_profile()
    if not p:
        return
    foods = all_foods()
    target = calc_target(p)["target"]
    st.subheader("✨ Meal ideas")
    st.write("Ask the AI helper for ideas that use foods from your list. "
             "The calories are always added up by the app, not by the AI.")

    meal = st.selectbox("Which meal?", MEALS)
    goal_kcal = st.number_input("Aim for about (kcal)", 100, 1500,
                                int(round(target * MEAL_SHARE[meal], -1)), step=50)
    pref = st.text_input("Anything we should keep in mind? (optional)", max_chars=100,
                         placeholder="e.g. vegetarian, quick, less oily")

    if st.button("Get ideas"):
        food_list = "\n".join(f"- {n} ({f['portion']})" for n, f in foods.items())
        try:
            r = ask_groq(
                "You are a friendly nutrition assistant for Pakistani home cooking. "
                "Suggest 3 meal ideas. Use ONLY foods from the list, with the exact "
                "name. Never use shaming or guilt language. Reply with JSON only: "
                '{"ideas":[{"title":"short title","items":[{"food":"exact name",'
                '"portions":1.5}],"tip":"one kind sentence"}]}. '
                "Portions must be between 0.5 and 4.",
                f"Meal: {meal}\nAim for about {goal_kcal} kcal.\n"
                f"Preferences: {pref or 'none'}\nFoods:\n{food_list}")
            lookup = {n.lower(): f for n, f in foods.items()}
            ideas = []
            for raw in r.get("ideas", [])[:3]:
                items = []
                for it in raw.get("items", []):
                    f = lookup.get(str(it.get("food", "")).lower())
                    if f:
                        qty = min(max(float(it.get("portions", 1)), 0.5), 4.0)
                        items.append({"food": f, "qty": qty})
                if items:
                    ideas.append({"title": str(raw.get("title", "Idea")),
                                  "tip": str(raw.get("tip", "")),
                                  "items": items, "meal": meal})
            st.session_state.ideas = ideas
            if not ideas:
                st.warning("No ideas this time. Please try again.")
        except Exception:
            st.error(AI_ERROR)

    for i, idea in enumerate(st.session_state.get("ideas", [])):
        t = totals([{**it["food"], "qty": it["qty"]} for it in idea["items"]])
        with st.container(border=True):
            st.markdown(f"**{idea['title']}** · {round(t['kcal'])} kcal")
            for it in idea["items"]:
                st.markdown(f"- {it['qty']:g} x {it['food']['name']} ({it['food']['portion']})")
            st.caption(f"Protein {t['protein']:.0f} g · Carbs {t['carbs']:.0f} g · "
                       f"Fat {t['fat']:.0f} g")
            if idea["tip"]:
                st.write(f"💡 {idea['tip']}")
            st.button("➕ Add to today's log", key=f"idea_{i}",
                      on_click=add_idea_to_log, args=(i,))


def page_backup():
    st.subheader("💾 Backup")
    st.info("Your data is saved in a file next to the app. On Streamlit Cloud "
            "that file can be reset when the app restarts, so please download "
            "a backup now and then.")
    st.download_button("⬇️ Download my data",
                       json.dumps(st.session_state.data, indent=2),
                       file_name="khana_tracker_backup.json", mime="application/json")

    upload = st.file_uploader("Restore from a backup file", type="json")
    if upload and st.button("Restore this backup"):
        try:
            d = json.load(upload)
            ok = (isinstance(d, dict) and isinstance(d.get("log", {}), dict)
                  and isinstance(d.get("custom_foods", []), list)
                  and (d.get("profile") is None or isinstance(d["profile"], dict)))
            if not ok:
                raise ValueError
            st.session_state.data = {**new_data(), **d}
            save_data()
            st.toast("Backup restored ✅")
            st.rerun()
        except Exception:
            st.error("That file does not look like a Khana Tracker backup.")

    st.subheader("Start over")
    sure = st.checkbox("Yes, delete all my data")
    if st.button("Delete everything", disabled=not sure):
        st.session_state.data = new_data()
        save_data()
        st.toast("All data deleted.")
        st.rerun()


# --------------------------------------------------------------------------
# 8. LOOK AND FEEL (works in light and dark mode)
# --------------------------------------------------------------------------
STYLE = """
<style>
html { font-size: 17px; }
.block-container { max-width: 860px; padding-top: 2rem; }
.stButton > button, .stDownloadButton > button,
[data-testid="stFormSubmitButton"] > button {
    width: 100%; min-height: 3.2rem; font-size: 1.1rem;
    font-weight: 600; border-radius: 14px;
}
[data-testid="stMetric"] {
    background: rgba(128, 128, 128, 0.12);
    border-radius: 16px; padding: 0.8rem 1rem;
}
[data-testid="stVerticalBlockBorderWrapper"] { border-radius: 16px; }
.stTabs [data-baseweb="tab"] { font-size: 1.05rem; padding: 0.7rem 0.9rem; }
</style>
"""


def main():
    st.markdown(STYLE, unsafe_allow_html=True)
    if "data" not in st.session_state:
        st.session_state.data = load_data()

    st.title("🍛 Khana Tracker")
    st.caption("A gentle way to keep track of your daily meals.")

    tabs = st.tabs(["📊 Dashboard", "🍽️ Food Log", "🥘 Foods", "👤 Profile",
                    "✨ Ideas", "💾 Backup"])
    for tab, page in zip(tabs, [page_dashboard, page_log, page_foods,
                                page_profile, page_ideas, page_backup]):
        with tab:
            page()

    st.divider()
    st.caption("General information only, not medical advice. For personal "
               "guidance, please speak with a doctor or registered dietitian.")


main()
