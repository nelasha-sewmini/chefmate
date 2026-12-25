import base64
from io import BytesIO
import os
import sqlite3
from datetime import date, datetime
from pathlib import Path

import streamlit as st
from PIL import Image
from google import genai
from google.genai import types

APP_DIR = Path(__file__).parent
DB_PATH = APP_DIR / "chefmate.db"

st.set_page_config(
    page_title="ChefMate AI | Smart Recipes, Cooking Assistant & Kitchen Tools",
    page_icon="🍳",
    layout="wide",
    initial_sidebar_state="expanded",
)


st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&family=Playfair+Display:wght@600;700;800&display=swap');

:root {
    --cm-green: #174c3c;
    --cm-dark: #10372d;
    --cm-light: #edf3ed;
    --cm-cream: #fbfaf6;
    --cm-gold: #d4a85f;
    --cm-text: #24352d;
}

.stApp {
    background: var(--cm-cream);
    color: var(--cm-text);
    font-family: 'DM Sans', sans-serif;
}

[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #e7f0e8, #f5f3e9);
    border-right: 1px solid #dce5dc;
}

[data-testid="stSidebar"] h1 {
    font-family: 'Playfair Display', serif;
    color: var(--cm-green);
}

[data-testid="stSidebar"] [data-testid="stRadio"] label {
    font-weight: 600;
}

h1, h2, h3 {
    font-family: 'Playfair Display', serif !important;
    color: var(--cm-green) !important;
}

.hero {
    background:
      radial-gradient(circle at 90% 20%, #477c60 0%, transparent 35%),
      linear-gradient(120deg, #10372d, #28634e);
    padding: 3rem 2.7rem;
    border-radius: 26px;
    color: white;
    margin-bottom: 2rem;
    box-shadow: 0 12px 35px rgba(16, 55, 45, 0.15);
}

.hero h1 {
    color: white !important;
    font-family: 'Playfair Display', serif !important;
    font-size: clamp(2.4rem, 5vw, 4rem);
    line-height: 1.12;
    margin: 0.7rem 0;
}

.hero p {
    color: #e5eee6;
    font-size: 1.08rem;
    max-width: 720px;
    line-height: 1.7;
}

.eyebrow {
    color: #e1c58d;
    text-transform: uppercase;
    letter-spacing: .18em;
    font-size: .75rem;
    font-weight: 800;
}

.feature {
    background: white;
    border: 1px solid #e5e9df;
    border-radius: 20px;
    padding: 1.4rem;
    min-height: 150px;
    box-shadow: 0 5px 18px rgba(30, 60, 40, 0.045);
    transition: transform .2s ease, box-shadow .2s ease;
}

.feature:hover {
    transform: translateY(-4px);
    box-shadow: 0 12px 25px rgba(30, 60, 40, 0.10);
}

.feature h3 {
    font-family: 'DM Sans', sans-serif !important;
    font-size: 1.05rem;
    font-weight: 800;
    margin-bottom: .6rem;
}

.small-muted {
    color: #68776d;
    font-size: .9rem;
    line-height: 1.6;
}

div.stButton > button {
    border-radius: 12px;
    font-weight: 700;
    min-height: 2.8rem;
    transition: all .2s ease;
}

div.stButton > button[kind="primary"],
div.stFormSubmitButton > button[kind="primary"] {
    background: var(--cm-green);
    border: 1px solid var(--cm-green);
    color: white;
}

div.stButton > button[kind="primary"]:hover,
div.stFormSubmitButton > button[kind="primary"]:hover {
    background: var(--cm-dark);
    border-color: var(--cm-dark);
    transform: translateY(-2px);
}

div[data-testid="stForm"] {
    background: white;
    border: 1px solid #e5e9df;
    padding: 1.5rem;
    border-radius: 18px;
    box-shadow: 0 5px 18px rgba(30, 60, 40, 0.04);
}

div[data-testid="stMetric"] {
    background: white;
    border: 1px solid #e5e9df;
    padding: 1rem;
    border-radius: 15px;
}

[data-testid="stExpander"] {
    background: white;
    border-radius: 14px;
    border: 1px solid #e5e9df;
}

hr {
    border-color: #e3e8df;
}

.small-footer {
    color: #718077;
    font-size: .85rem;
    text-align: center;
    padding: 1rem 0;
}

@media (max-width: 768px) {
    .hero {
        padding: 2rem 1.3rem;
        border-radius: 18px;
    }
}
</style>
""", unsafe_allow_html=True)


def db():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.execute("""CREATE TABLE IF NOT EXISTS saved_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        item_type TEXT NOT NULL,
        title TEXT NOT NULL,
        content TEXT NOT NULL,
        created_at TEXT NOT NULL
    )""")
    conn.execute("""CREATE TABLE IF NOT EXISTS pantry (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ingredient TEXT NOT NULL,
        quantity TEXT,
        expiry TEXT
    )""")
    conn.commit()
    return conn

conn = db()

def get_api_key():
    try:
        return st.secrets.get("GEMINI_API_KEY", "")
    except Exception:
        return os.getenv("GEMINI_API_KEY", "")

def ai_client():
    key = get_api_key()
    if not key:
        return None
    return genai.Client(api_key=key)

def ask_gemini(prompt, image=None):
    client = ai_client()
    if client is None:
        st.error("Gemini API key not configured. Add GEMINI_API_KEY in Streamlit app Secrets. See SETUP.md.")
        return None
    contents = [prompt]
    if image is not None:
        image.seek(0)
        contents.append(Image.open(image))
    try:
        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=contents,
            config=types.GenerateContentConfig(temperature=0.7),
        )
        return response.text or "The AI returned an empty response."
    except Exception as exc:
        st.error(f"Gemini request failed: {exc}")
        return None

def save_item(item_type, title, content):
    conn.execute(
        "INSERT INTO saved_items(item_type,title,content,created_at) VALUES(?,?,?,?)",
        (item_type, title[:200], content, datetime.now().isoformat(timespec="seconds"))
    )
    conn.commit()

def show_ai_result(result, kind, title):
    if result:
        st.markdown(result)
        st.button(
            "💾 Save this result",
            key=f"save_{kind}_{title}",
            on_click=save_item,
            args=(kind, title, result),
        )


def page_home():
    st.markdown("""
    <div class="hero">
        <div class="eyebrow">✦ YOUR PERSONAL AI KITCHEN</div>
        <h1>Cook smarter.<br>Eat better. Create more.</h1>
        <p>
            Welcome to ChefMate AI — your intelligent cooking companion.
            Discover delicious recipes, explore new cuisines, manage your
            kitchen and turn everyday ingredients into extraordinary meals.
        </p>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("### Your kitchen at a glance")

    a, b, c, d = st.columns(4)
    a.metric("AI Kitchen Tools", "15+", "All in one place")
    b.metric("Smart Recipes", "AI Powered", "Personalized ideas")
    c.metric("Food Recognition", "Image AI", "Upload & discover")
    d.metric("Your Workspace", "Personal", "Save your results")

    st.divider()

    st.markdown("### ✨ What would you like to do today?")
    st.write("Choose a tool and let ChefMate help you.")

    features = [
        ("🥘", "AI Recipe Generator",
         "Create delicious recipes using ingredients you already have.",
         "AI Recipe Generator"),
        ("📸", "Food Recognition",
         "Upload a photo and discover ingredients or prepared dishes.",
         "Food & Ingredient Recognition"),
        ("🔄", "Ingredient Substitution",
         "Find alternatives for missing ingredients and dietary needs.",
         "Ingredient Substitution"),
        ("⚖️", "Recipe Scaling",
         "Adjust ingredient quantities for any number of servings.",
         "Recipe Scaling Calculator"),
        ("👩‍🍳", "Cooking Assistant",
         "Get practical cooking guidance and step-by-step help.",
         "AI Cooking Assistant"),
        ("🎨", "Food Plating Designer",
         "Explore creative presentation ideas for your dishes.",
         "Food Plating Designer"),
        ("🍽️", "Restaurant Menu Studio",
         "Build attractive menus for restaurants and food businesses.",
         "Restaurant Menu Generator"),
        ("💰", "Food Cost Calculator",
         "Calculate ingredient costs and indicative selling prices.",
         "Food Cost Calculator"),
        ("🥗", "Nutrition Analyzer",
         "Explore estimated calories and nutritional information.",
         "Nutrition Analyzer"),
        ("📅", "AI Meal Planner",
         "Organize meals around your schedule, budget and preferences.",
         "AI Meal Planner"),
        ("🌱", "Pantry Assistant",
         "Use available ingredients and reduce unnecessary food waste.",
         "Pantry & Food Waste Assistant"),
        ("🛒", "Shopping List",
         "Create organized shopping lists with estimated quantities.",
         "Shopping List Generator"),
        ("⭐", "Review Analyzer",
         "Understand customer feedback and discover improvements.",
         "Customer Review Analyzer"),
        ("🌍", "International Cuisine",
         "Explore dishes, ingredients and cooking traditions worldwide.",
         "International Cuisine Expert"),
        ("📚", "Saved Results",
         "Return to your saved recipes and other AI creations.",
         "Saved Results"),
    ]

    for start in range(0, len(features), 3):
        cols = st.columns(3)
        for col, feature in zip(cols, features[start:start + 3]):
            icon, title, description, destination = feature
            with col:
                st.markdown(
                    f"""
                    <div class="feature">
                        <div style="font-size:2rem;margin-bottom:10px;">
                            {icon}
                        </div>
                        <h3>{title}</h3>
                        <div class="small-muted">{description}</div>
                    </div>
                    """,
                    unsafe_allow_html=True
                )
                if st.button(
                    f"Open {title} →",
                    key=f"home_{destination}",
                    use_container_width=True
                ):
                    st.session_state.page = destination
                    st.rerun()

    st.divider()

    st.markdown("""
    <div class="hero">
        <div class="eyebrow">✦ YOUR NEXT KITCHEN ADVENTURE</div>
        <h1>Have ingredients?<br>We have ideas.</h1>
        <p>
            Start with what is already in your kitchen.
            Let ChefMate turn simple ingredients into something special.
        </p>
    </div>
    """, unsafe_allow_html=True)

    left, middle, right = st.columns(3)

    with left:
        if st.button("🥘 Create a Recipe", type="primary",
                     use_container_width=True):
            st.session_state.page = "AI Recipe Generator"
            st.rerun()

    with middle:
        if st.button("📸 Recognize Food", use_container_width=True):
            st.session_state.page = "Food & Ingredient Recognition"
            st.rerun()

    with right:
        if st.button("🎨 Design a Dish", use_container_width=True):
            st.session_state.page = "Food Plating Designer"
            st.rerun()

    st.caption(
        "ChefMate AI uses AI-generated guidance. Always verify food "
        "safety, allergies, nutrition and ingredient information."
    )


def page_recipe():
    st.header("🥘 AI Recipe Generator")
    st.write("Create a recipe around the ingredients, cuisine, budget and time you have.")
    with st.form("recipe_form"):
        ingredients = st.text_area("Available ingredients", placeholder="e.g. chicken, rice, onions, tomatoes, coconut milk")
        cuisine = st.selectbox("Cuisine", ["Any","Sri Lankan","Indian","Italian","Chinese","Japanese","Thai","Mexican","Mediterranean","French"])
        budget = st.text_input("Budget (optional)", placeholder="e.g. LKR 1500")
        minutes = st.slider("Maximum cooking time", 10, 180, 45)
        diet = st.text_input("Dietary needs or allergies (optional)")
        submitted = st.form_submit_button("✨ Generate recipe", type="primary")
    if submitted:
        if not ingredients.strip():
            st.warning("Enter at least one ingredient.")
        else:
            prompt = f"""Act as a careful professional chef. Create one practical recipe using these available ingredients: {ingredients}.
Cuisine: {cuisine}. Budget: {budget or 'not specified'}. Maximum time: {minutes} minutes. Dietary needs/allergies: {diet or 'not specified'}.
Return: recipe title, short description, prep/cook/total time, servings, ingredients with quantities, numbered method, chef tips, possible allergens, and substitutions. Do not claim an allergy-safe result unless ingredients and cross-contamination are verified. Use clear Markdown."""
            with st.spinner("ChefMate is creating your recipe..."):
                result = ask_gemini(prompt)
            show_ai_result(result, "recipe", "Generated recipe")

def page_recognition():
    st.header("📷 Food & Ingredient Recognition")
    st.write("Upload a clear photograph. AI will describe what it can recognise and suggest ways to use it.")
    uploaded = st.file_uploader("Upload a food or ingredient photo", type=["jpg","jpeg","png","webp"])
    mode = st.radio("What should ChefMate analyse?", ["Identify ingredients","Identify a prepared dish","Both"], horizontal=True)
    if uploaded:
        st.image(uploaded, caption="Uploaded image", use_container_width=True)
        if st.button("🔍 Analyse image", type="primary"):
            prompt = f"""Analyse this image for: {mode}. List only visual observations and likely identifications, with confidence (high/medium/low). Mention uncertainty and do not invent ingredients that cannot be seen. Suggest 3 suitable dish ideas. If it is prepared food, describe likely components but do not assert exact ingredients or allergen safety."""
            with st.spinner("Analysing image..."):
                result = ask_gemini(prompt, uploaded)
            show_ai_result(result, "image_analysis", "Image analysis")

def page_substitution():
    st.header("🔁 Ingredient Substitution")
    with st.form("sub_form"):
        original = st.text_input("Ingredient to replace")
        reason = st.selectbox("Why do you need a substitute?", ["Unavailable","Allergy or intolerance","Lower cost","Vegetarian or vegan","Different flavour"])
        dish = st.text_input("What are you cooking?")
        submit = st.form_submit_button("Find substitutes", type="primary")
    if submit:
        if original.strip():
            with st.spinner("Finding alternatives..."):
                result = ask_gemini(f"Suggest substitutes for {original} in {dish or 'a general recipe'}. Reason: {reason}. Give 3-5 options, quantities/equivalences, how taste/texture changes, and warnings. If allergy-related, clearly warn about cross-contact and label verification; do not guarantee safety.")
            show_ai_result(result, "substitution", f"Substitutes for {original}")
        else: st.warning("Enter an ingredient.")


def page_scaling():
    import re

    st.header("⚖️ Recipe Scaling Calculator")
    st.write("Adjust ingredient quantities automatically for your desired servings.")

    with st.form("scale_form"):
        col1, col2 = st.columns(2)

        with col1:
            base = st.number_input("Original servings", min_value=1, value=4)

        with col2:
            target = st.number_input("Desired servings", min_value=1, value=6)

        ingredients = st.text_area(
            "Ingredients and original quantities",
            placeholder="2 cups rice\n500 g chicken\n1 tbsp oil\n0.5 tsp salt"
        )

        submit = st.form_submit_button(
            "Calculate scaled recipe",
            type="primary",
            use_container_width=True
        )

    if submit:
        if not ingredients.strip():
            st.warning("Please enter your ingredients first.")
            return

        factor = target / base

        st.divider()
        st.subheader("Your scaled recipe")

        col1, col2, col3 = st.columns(3)
        col1.metric("Original servings", int(base))
        col2.metric("New servings", int(target))
        col3.metric("Scaling factor", f"{factor:.2f}×")

        st.markdown("### 🥘 Adjusted ingredients")

        for line in ingredients.splitlines():
            line = line.strip()

            if not line:
                continue

            match = re.match(
                r"^(\d+\s+\d+/\d+|\d+/\d+|\d+(?:\.\d+)?)\s*(.*)$",
                line
            )

            if not match:
                st.write(f"• {line} → Manual adjustment needed")
                continue

            quantity_text = match.group(1)
            remainder = match.group(2)

            try:
                if " " in quantity_text:
                    whole, fraction = quantity_text.split()
                    numerator, denominator = fraction.split("/")
                    quantity = float(whole) + float(numerator) / float(denominator)

                elif "/" in quantity_text:
                    numerator, denominator = quantity_text.split("/")
                    quantity = float(numerator) / float(denominator)

                else:
                    quantity = float(quantity_text)

                new_quantity = quantity * factor

                if new_quantity.is_integer():
                    display = str(int(new_quantity))
                else:
                    display = f"{new_quantity:.2f}".rstrip("0").rstrip(".")

                st.write(f"• {line} → **{display} {remainder}**")

            except (ValueError, ZeroDivisionError):
                st.write(f"• {line} → Manual adjustment needed")

        st.success("Your ingredient quantities have been scaled!")

        st.info(
            "Cooking time, seasoning and pan size may need manual adjustment. "
            "Check complex quantities before cooking."
        )

def page_assistant():
    st.header("👩‍🍳 AI Cooking Assistant")
    st.write("Ask questions about techniques, ingredients, troubleshooting and cooking steps.")
    if "chat" not in st.session_state: st.session_state.chat = []
    for item in st.session_state.chat:
        with st.chat_message(item["role"]): st.markdown(item["content"])
    prompt = st.chat_input("Ask ChefMate a cooking question...")
    if prompt:
        st.session_state.chat.append({"role":"user","content":prompt})
        with st.chat_message("user"): st.markdown(prompt)
        history = "\n".join(f'{x["role"]}: {x["content"]}' for x in st.session_state.chat[-12:])
        with st.chat_message("assistant"):
            with st.spinner("Thinking..."):
                answer = ask_gemini("You are ChefMate, a helpful and careful cooking assistant. Give practical, clear instructions. Be cautious with food safety, allergies and cooking temperatures. Conversation:\n"+history)
            if answer:
                st.markdown(answer)
                st.session_state.chat.append({"role":"assistant","content":answer})
    if st.button("Clear conversation"):
        st.session_state.chat = []; st.rerun()


def page_plating():
    st.header("🎨 AI Food Plating Designer")
    st.write(
        "Transform your dish into a professional restaurant-style "
        "presentation with an AI-generated image."
    )

    with st.form("plating"):
        dish = st.text_input(
            "Dish name",
            placeholder="e.g. Sri Lankan chicken kottu"
        )

        style = st.selectbox(
            "Presentation style",
            [
                "Fine dining",
                "Modern casual",
                "Rustic",
                "Minimalist",
                "Traditional",
                "Luxury restaurant"
            ]
        )

        plate = st.selectbox(
            "Plate style",
            [
                "White ceramic plate",
                "Black luxury plate",
                "Rustic ceramic plate",
                "Modern artistic plate",
                "Traditional serving dish"
            ]
        )

        equipment = st.text_input(
            "Available garnishes or decorations (optional)",
            placeholder="e.g. coriander, lime, microgreens"
        )

        submit = st.form_submit_button(
            "✨ Generate Plating Design",
            type="primary",
            use_container_width=True
        )

    if submit:
        if not dish.strip():
            st.warning("Please enter a dish name.")
            return

        client = ai_client()

        if client is None:
            st.error("Please configure your Gemini API key first.")
            return

        description_prompt = f"""
        Act as a professional fine-dining chef and food stylist.

        Create a professional plating concept for: {dish}

        Presentation style: {style}
        Plate: {plate}
        Available garnishes: {equipment or "Chef's choice"}

        Explain:
        1. Plate arrangement
        2. Food positioning
        3. Colour balance
        4. Sauce decoration
        5. Garnishes
        6. Step-by-step plating instructions

        Make the concept practical and visually attractive.
        """

        image_prompt = f"""
        Create a highly realistic professional food photography image
        of {dish}, beautifully plated in a {plate}.

        Presentation style: {style}.
        Available garnishes: {equipment or "appropriate chef-selected garnishes"}.

        Show:
        - The complete finished dish on the plate.
        - Beautiful professional restaurant presentation.
        - Carefully arranged ingredients.
        - Attractive colours, textures and realistic food details.
        - Elegant garnishing and sauce decoration.
        - Professional studio food photography.
        - Soft natural lighting.
        - A clean, sophisticated restaurant background.

        Photograph the dish from a slightly elevated 45-degree angle.
        Make the food look appetizing and realistic.

        IMPORTANT:
        Generate an actual food photograph, not a drawing,
        infographic, menu, collage or text-based design.
        Do not include words or watermarks.
        """

        
        try:
            with st.spinner(
                "👩‍🍳 ChefMate is designing your plate and creating its image..."
            ):
                # Generate the written plating concept
                description = ask_gemini(description_prompt)

                # Generate the actual food image
                image_response = client.interactions.create(
                    model="gemini-3.1-flash-lite-image",
                    input=image_prompt,
                    response_modalities=["IMAGE"]
                )

                generated_image = image_response.output_image

                if not generated_image or not generated_image.data:
                    st.error("The image model did not return an image.")
                    return

                image_bytes = base64.b64decode(
                    generated_image.data
                )

            st.success("Your plating design is ready!")

            st.subheader("📝 Professional Plating Concept")

            if description:
                st.markdown(description)
                show_ai_result(
                    description,
                    "plating",
                    f"Plating {dish}"
                )

            st.divider()

            st.subheader("📸 Your AI-Generated Plate")

            st.image(
                BytesIO(image_bytes),
                caption=f"ChefMate AI plating design: {dish}",
                use_container_width=True
            )

            st.download_button(
                label="⬇️ Download Plating Image",
                data=image_bytes,
                file_name="chefmate_plating_design.png",
                mime="image/png",
                use_container_width=True
            )

        except Exception as exc:
            st.error(f"Could not generate the plating design: {exc}")
            st.info(
                "Check your Gemini API key, model access and API quota."
            )


                
image_response = client.interactions.create(
    model="gemini-nano-banana-3",
    input=image_prompt,
    generation_config={
        "thinking_level": "MINIMAL"
    },
    response_format={
        "type": "image",
        "image_size": "1K"
    }
)


                generated_image = image_response.output_image

                if not generated_image or not generated_image.data:
                    st.error("The image model did not return an image.")
                    return

                image_bytes = base64.b64decode(
                    generated_image.data
                )

            st.success("Your plating design is ready!")

            st.subheader("📝 Professional Plating Concept")

            if description:
                st.markdown(description)

                show_ai_result(
                    description,
                    "plating",
                    f"Plating {dish}"
                )

            st.divider()

            st.subheader("📸 Your AI-Generated Plate")

            st.image(
                BytesIO(image_bytes),
                caption=f"ChefMate AI plating design: {dish}",
                use_container_width=True
            )

            st.download_button(
                label="⬇️ Download Plating Image",
                data=image_bytes,
                file_name="chefmate_plating_design.png",
                mime="image/png",
                use_container_width=True
            )

        except Exception as exc:
            st.error(
                f"Could not generate the plating design: {exc}"
            )
            st.info(
                "Check your Gemini API key, model access and available "
                "API quota, then try again."
            )


def page_menu():
    st.header("🍽️ Restaurant Menu Generator")
    with st.form("menu"):
        restaurant = st.text_input("Restaurant concept/name")
        cuisine = st.selectbox("Cuisine type", ["Sri Lankan","Fusion","Italian","Indian","Chinese","Japanese","International","Other"])
        audience = st.text_input("Target customers")
        budget = st.text_input("Target price range (optional)")
        count = st.slider("Number of menu items", 5, 30, 12)
        submit = st.form_submit_button("Generate restaurant menu", type="primary")
    if submit:
        result = ask_gemini(f"Design a coherent professional {cuisine} restaurant menu for {restaurant or 'a new restaurant'}. Target customers: {audience or 'general'}. Price range: {budget or 'not specified'}. Include {count} items grouped into categories, short descriptions, suggested prices only if enough context is available (otherwise mark as placeholders), and vegetarian indicators. Do not invent verified costs.")
        show_ai_result(result, "menu", f"{restaurant or cuisine} menu")


def page_cost():
    st.header("💰 Food Cost & Selling Price Calculator")
    st.write(
        "Calculate total recipe costs, cost per portion "
        "and an indicative selling price."
    )

    with st.form("cost"):
        raw = st.text_area(
            "Ingredient costs (one per line: ingredient, cost)",
            placeholder="Chicken, 800\nRice, 150\nVegetables, 250\nCoconut milk, 200"
        )

        portions = st.number_input(
            "Number of portions",
            min_value=1,
            value=4
        )

        target_pct = st.slider(
            "Target food-cost percentage",
            min_value=10,
            max_value=80,
            value=30
        )

        submit = st.form_submit_button(
            "Calculate costs",
            type="primary",
            use_container_width=True
        )

    if submit:
        if not raw.strip():
            st.warning("Please enter your ingredient costs.")
            return

        items = []
        errors = []

        for line_number, line in enumerate(raw.splitlines(), start=1):
            line = line.strip()

            if not line:
                continue

            try:
                name, value = line.rsplit(",", 1)
                name = name.strip()
                value = float(value.strip())

                if not name:
                    raise ValueError("Missing ingredient name")

                if value < 0:
                    raise ValueError("Cost cannot be negative")

                items.append((name, value))

            except ValueError:
                errors.append(f"Line {line_number}: {line}")

        if errors:
            st.warning("Some entries could not be calculated:")
            for error in errors:
                st.write(f"• {error}")

        if not items:
            st.error("Please enter at least one valid ingredient and cost.")
            return

        total = sum(value for _, value in items)
        portion = total / portions
        selling = portion / (target_pct / 100)

        st.divider()
        st.subheader("📊 Ingredient cost breakdown")

        for name, value in items:
            st.write(f"**{name}** — {value:,.2f}")

        st.divider()

        a, b, c = st.columns(3)

        a.metric("Total ingredient cost", f"{total:,.2f}")
        b.metric("Cost per portion", f"{portion:,.2f}")
        c.metric("Suggested selling price", f"{selling:,.2f}")

        st.success("All valid ingredient costs have been calculated!")

        st.info(
            f"At a {target_pct}% food-cost target, your suggested "
            f"selling price is {selling:,.2f} per portion."
        )

        st.caption(
            "This is an indicative price. Labour, utilities, rent, "
            "packaging, taxes and other overheads are excluded. "
            "Use the same currency for all ingredient costs."
        )

def page_nutrition():
    st.header("🥗 AI Nutrition Estimator")
    st.warning("Nutrition values are approximate estimates, not laboratory analysis or medical advice.")
    with st.form("nutrition"):
        ingredients = st.text_area("Ingredients with quantities", placeholder="100 g rice\n150 g chicken breast\n1 tbsp olive oil")
        servings = st.number_input("Servings", min_value=1, value=2)
        submit = st.form_submit_button("Estimate nutrition", type="primary")
    if submit and ingredients:
        result = ask_gemini(f"Estimate calories, protein, carbohydrates, fat and fibre for this recipe: {ingredients}. Number of servings: {servings}. State assumptions, estimate per full recipe and per serving, and explain uncertainty. Do not present as exact medical nutrition data.")
        show_ai_result(result, "nutrition", "Nutrition estimate")



def page_mealplan():
    st.header("📅 AI Meal Planner")
    st.write(
        "Create personalized daily meal plans with recipes, "
        "preparation instructions and a complete shopping list."
    )

    with st.form("mealplan"):
        days = st.selectbox("Plan length", [1, 3, 5, 7])
        people = st.number_input("Number of people", min_value=1, value=2)
        budget = st.text_input(
            "Total budget (optional)",
            placeholder="e.g. LKR 15,000"
        )
        preference = st.text_input(
            "Food preferences / restrictions",
            placeholder="e.g. Sri Lankan meals, vegetarian, high protein"
        )

        meals = st.multiselect(
            "Meals to include",
            ["Breakfast", "Lunch", "Dinner", "Snacks"],
            default=["Breakfast", "Lunch", "Dinner"]
        )

        submit = st.form_submit_button(
            "Create complete meal plan",
            type="primary",
            use_container_width=True
        )

    if submit:
        if not meals:
            st.warning("Please select at least one meal.")
            return

        meal_list = ", ".join(meals)
        daily_results = []

        st.subheader("🍽️ Your personalized meal plan")
        progress = st.progress(0)

        for day in range(1, days + 1):
            st.write(f"Preparing Day {day} of {days}...")

            prompt = f"""
            You are a professional chef and meal-planning expert.

            Create DAY {day} of a {days}-day meal plan.

            IMPORTANT:
            - Plan meals for exactly {people} people.
            - Include EVERY meal selected: {meal_list}.
            - Include each selected meal exactly once.
            - Do not add unselected meals.
            - Give different dishes across the week where practical.
            - Provide realistic ingredient quantities.
            - Include clear preparation instructions for each dish.
            - Consider nutritional balance and variety.
            - Respect the user's dietary restrictions.

            Food preferences and restrictions:
            {preference or "None specified"}

            Total budget for the COMPLETE {days}-day plan:
            {budget or "Not specified"}

            Do not treat the total budget as a daily budget.

            OUTPUT FORMAT:

            # DAY {day}

            For each selected meal, use:

            ## Meal name
            **Dish:** Dish name

            **Ingredients:**
            - Ingredient and quantity

            **Preparation:**
            Numbered cooking instructions.

            Provide complete details for this day only.
            Do not create other days or a shopping list.
            """

            result = ask_gemini(prompt)

            if not result:
                st.error(
                    f"Day {day} could not be generated. "
                    "Please try again later."
                )
                return

            daily_results.append(result)
            progress.progress(day / days)

        st.success(f"All {days} days have been generated!")

        complete_plan = "\n\n---\n\n".join(daily_results)

        st.markdown(complete_plan)

        st.subheader("🛒 Creating your consolidated shopping list...")

        shopping_prompt = f"""
        You are an expert grocery and meal-planning assistant.

        Create ONE consolidated shopping list for this complete meal plan.

        Number of people: {people}
        Number of days: {days}
        Budget: {budget or "Not specified"}

        MEAL PLAN:
        {complete_plan}

        REQUIREMENTS:
        1. Include ingredients from EVERY day and EVERY meal.
        2. Combine duplicate ingredients.
        3. Add quantities together where possible.
        4. Organize ingredients into grocery categories.
        5. Do not include ingredients that are not in the meal plan.
        6. Do not omit ingredients.
        7. Provide a total estimated cost only if reasonable pricing
           information is available.
        8. Use the currency specified in the budget. If none is
           specified, do not invent a currency or price.

        Output a clearly organized consolidated shopping list.
        """

        shopping_result = ask_gemini(shopping_prompt)

        if shopping_result:
            st.markdown("## 🛒 Consolidated Shopping List")
            st.markdown(shopping_result)
            complete_plan += (
                "\n\n# CONSOLIDATED SHOPPING LIST\n\n"
                + shopping_result
            )

        st.caption(
            "Please verify ingredient quantities, food allergies, "
            "dietary restrictions and estimated prices before shopping."
        )

        show_ai_result(
            complete_plan,
            "meal_plan",
            f"{days}-day meal plan"
        )


def page_inventory():
    st.header("🥬 Pantry & Food Waste Assistant")
    st.write("Keep a simple pantry list and ask ChefMate for ideas to use items approaching expiry.")
    with st.form("pantry_add"):
        ingredient = st.text_input("Ingredient")
        quantity = st.text_input("Quantity (optional)")
        expiry = st.date_input("Expiry date", value=date.today())
        submit = st.form_submit_button("Add to pantry")
    if submit and ingredient:
        conn.execute("INSERT INTO pantry(ingredient,quantity,expiry) VALUES(?,?,?)",(ingredient,quantity,str(expiry)))
        conn.commit(); st.success("Ingredient added.")
    rows = conn.execute("SELECT id,ingredient,quantity,expiry FROM pantry ORDER BY expiry").fetchall()
    if rows:
        st.subheader("Your pantry")
        for rid,name,qty,exp in rows:
            col1,col2 = st.columns([5,1])
            col1.write(f"**{name}** — {qty or 'quantity not set'} · expiry: {exp}")
            if col2.button("Remove", key=f"del_{rid}"):
                conn.execute("DELETE FROM pantry WHERE id=?",(rid,)); conn.commit(); st.rerun()
        if st.button("Suggest recipes using my pantry", type="primary"):
            pantry_text = "\n".join(f"{r[1]} ({r[2]}) expires {r[3]}" for r in rows)
            result = ask_gemini("Suggest recipes prioritising ingredients that expire soon. Pantry:\n"+pantry_text+"\nGive practical recipes and food-safety reminders. Never recommend using food that appears spoiled.")
            show_ai_result(result, "pantry_recipes", "Pantry recipe ideas")
    else:
        st.info("Your pantry is empty. Add ingredients above.")

def page_shopping():
    st.header("🛒 AI Shopping List Generator")
    with st.form("shopping"):
        recipes = st.text_area("Recipes or menu items", placeholder="Chicken curry, rice, dhal...")
        people = st.number_input("Number of people", min_value=1, value=4)
        submit = st.form_submit_button("Generate shopping list", type="primary")
    if submit and recipes:
        result = ask_gemini(f"Create a consolidated shopping list for {people} people based on: {recipes}. Group by produce, protein, dairy, pantry and other. Combine duplicates, provide estimated quantities and mark uncertain amounts.")
        show_ai_result(result, "shopping_list", "Shopping list")

def page_reviews():
    st.header("⭐ Restaurant Customer Review Analyzer")
    with st.form("reviews"):
        reviews = st.text_area("Paste customer reviews", height=180)
        submit = st.form_submit_button("Analyse reviews", type="primary")
    if submit and reviews:
        result = ask_gemini("Analyse these customer reviews. Summarise recurring positive themes, complaints, service/food/price issues, actionable improvements and representative short paraphrases. Do not invent statistics or customer identities.\n\n"+reviews)
        show_ai_result(result, "review_analysis", "Customer review analysis")

def page_cuisine():
    st.header("🌍 International Cuisine Expert")
    with st.form("cuisine"):
        country = st.text_input("Country or cuisine", placeholder="e.g. Sri Lanka, Japan, Mexico")
        topic = st.selectbox("Explore", ["Famous dishes","Traditional ingredients","Cooking techniques","Food culture","Beginner's guide"])
        submit = st.form_submit_button("Explore cuisine", type="primary")
    if submit and country:
        result = ask_gemini(f"Explain {topic.lower()} for {country}. Be culturally respectful, distinguish regional variation, explain unfamiliar ingredients and offer a beginner-friendly example.")
        show_ai_result(result, "cuisine", f"{country} {topic}")

def page_saved():
    st.header("📚 Saved ChefMate Results")
    rows = conn.execute("SELECT id,item_type,title,content,created_at FROM saved_items ORDER BY id DESC").fetchall()
    if not rows:
        st.info("No saved results yet. Generate something and use its Save button.")
    for rid,kind,title,content,created in rows:
        with st.expander(f"{title} · {kind} · {created}"):
            st.markdown(content)
            if st.button("Delete", key=f"saved_del_{rid}"):
                conn.execute("DELETE FROM saved_items WHERE id=?",(rid,)); conn.commit(); st.rerun()

PAGES = {
    "Home": page_home,
    "AI Recipe Generator": page_recipe,
    "Food & Ingredient Recognition": page_recognition,
    "Ingredient Substitution": page_substitution,
    "Recipe Scaling Calculator": page_scaling,
    "AI Cooking Assistant": page_assistant,
    "Food Plating Designer": page_plating,
    "Restaurant Menu Generator": page_menu,
    "Food Cost Calculator": page_cost,
    "Nutrition Analyzer": page_nutrition,
    "AI Meal Planner": page_mealplan,
    "Pantry & Food Waste Assistant": page_inventory,
    "Shopping List Generator": page_shopping,
    "Customer Review Analyzer": page_reviews,
    "International Cuisine Expert": page_cuisine,
    "Saved Results": page_saved,
}


# PREMIUM SIDEBAR
st.sidebar.markdown("# 🍳 ChefMate AI")
st.sidebar.caption("YOUR INTELLIGENT KITCHEN COMPANION")

st.sidebar.divider()

st.sidebar.markdown("### Explore your kitchen")

default_page = st.session_state.get("page", "Home")
page_names = list(PAGES.keys())

if default_page not in page_names:
    default_page = "Home"

selected = st.sidebar.radio(
    "Navigation",
    page_names,
    index=page_names.index(default_page),
    label_visibility="collapsed"
)

st.session_state.page = selected

st.sidebar.divider()

st.sidebar.markdown("### Kitchen status")

if get_api_key():
    st.sidebar.success("Gemini AI key detected")
else:
    st.sidebar.warning("Gemini API key not configured")

saved_total = conn.execute(
    "SELECT COUNT(*) FROM saved_items"
).fetchone()[0]

pantry_total = conn.execute(
    "SELECT COUNT(*) FROM pantry"
).fetchone()[0]

st.sidebar.metric("Saved creations", saved_total)
st.sidebar.metric("Pantry ingredients", pantry_total)

st.sidebar.divider()

st.sidebar.markdown("""
<div style="text-align:center;padding:12px 4px;">
    <div style="font-size:2rem;">🌿</div>
    <strong style="color:#174c3c;">Cook smarter. Live better.</strong>
    <p style="font-size:12px;color:#718077;">
        Powered by Google Gemini
    </p>
</div>
""", unsafe_allow_html=True)

st.sidebar.caption(
    "AI-generated nutrition, allergen and food-safety guidance "
    "must always be independently verified."
)
# DISPLAY SELECTED PAGE
st.divider()

PAGES[selected]()

# FOOTER
st.markdown("""
<div class="small-footer">
    © 2026 ChefMate AI · Cook smarter. Live better. 🍃
</div>
""", unsafe_allow_html=True)

