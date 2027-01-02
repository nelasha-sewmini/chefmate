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
    """Initialize and safely connect to the ChefMate database."""

    connection = None

    try:
        connection = sqlite3.connect(
            DB_PATH,
            check_same_thread=False,
            timeout=30
        )

        # Wait for database locks instead of failing immediately.
        connection.execute("PRAGMA busy_timeout = 30000")

        # Enable foreign-key enforcement.
        connection.execute("PRAGMA foreign_keys = ON")

        # Create saved results table.
        connection.execute("""
            CREATE TABLE IF NOT EXISTS saved_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                item_type TEXT NOT NULL,
                title TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)

        # Create pantry table.
        connection.execute("""
            CREATE TABLE IF NOT EXISTS pantry (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ingredient TEXT NOT NULL,
                quantity TEXT,
                expiry TEXT
            )
        """)

        connection.commit()

        return connection

    except sqlite3.Error:
        if connection is not None:
            connection.close()

        st.error(
            "ChefMate could not initialize its database. "
            "Please check the database configuration and try again."
        )
        st.stop()




conn = db()

def get_api_key():
    """Safely retrieve the Gemini API key."""
    try:
        key = st.secrets.get("GEMINI_API_KEY", "")
        if key:
            return str(key).strip()
    except Exception:
        pass

    return os.getenv("GEMINI_API_KEY", "").strip()


def ai_client():
    """Create the Gemini client safely."""
    key = get_api_key()

    if not key:
        return None

    try:
        return genai.Client(api_key=key)
    except Exception:
        return None


def ask_gemini(prompt, image=None):
    """Send a validated request to Gemini and handle failures safely."""

    if not isinstance(prompt, str) or not prompt.strip():
        st.warning(
            "Please enter some information before requesting AI assistance."
        )
        return None

    prompt = prompt.strip()

    # Prevent unnecessarily large requests.
    if len(prompt) > 30000:
        st.warning(
            "Your request is too long. Please shorten it and try again."
        )
        return None

    try:
        client = ai_client()

        if client is None:
            st.error(
                "ChefMate AI is not configured correctly. "
                "Please check GEMINI_API_KEY in Streamlit Secrets."
            )
            return None

        contents = [prompt]

        # Prepare an uploaded image safely.
        if image is not None:
            try:
                image.seek(0)

                with Image.open(image) as opened_image:
                    opened_image.load()
                    prepared_image = opened_image.convert("RGB")

                contents.append(prepared_image)

            except Exception:
                st.error(
                    "ChefMate could not read this image. "
                    "Please upload a valid JPG, JPEG, PNG or WEBP image."
                )
                return None

        # Request an AI response.
        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=contents,
            config=types.GenerateContentConfig(
                temperature=0.7
            ),
        )

        # Safely extract the response.
        result = getattr(response, "text", None)

        if not isinstance(result, str) or not result.strip():
            st.warning(
                "Gemini returned an empty response. "
                "Please try again with a different request."
            )
            return None

        return result.strip()

    except Exception as exc:
        error_message = str(exc).lower()

        if (
            "429" in error_message
            or "resource_exhausted" in error_message
            or "quota" in error_message
        ):
            st.error(
                "ChefMate AI has reached its current request limit. "
                "Please wait and try again later."
            )

        elif "403" in error_message or "permission" in error_message:
            st.error(
                "Gemini access was denied. Please check your API key "
                "and its permissions."
            )

        elif "401" in error_message or "unauthorized" in error_message:
            st.error(
                "Gemini authentication failed. Please check your API key."
            )

        elif (
            "timeout" in error_message
            or "connection" in error_message
        ):
            st.error(
                "ChefMate could not connect to Gemini. "
                "Please check your internet connection."
            )

        else:
            st.error(
                "ChefMate could not complete the AI request. "
                "Please try again later."
            )

        return None

def save_item(item_type, title, content):
    """Save an AI result safely in the database."""

    if not isinstance(content, str) or not content.strip():
        st.warning("Cannot save an empty result.")
        return

    if not item_type or not title:
        st.warning("The result category or title is missing.")
        return

    try:
        conn.execute(
            """
            INSERT INTO saved_items
            (item_type, title, content, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (
                str(item_type).strip(),
                str(title).strip()[:200],
                content.strip(),
                datetime.now().isoformat(timespec="seconds")
            )
        )

        conn.commit()

        st.success("Your result has been saved successfully!")

    except Exception:
        try:
            conn.rollback()
        except Exception:
            pass

        st.error(
            "ChefMate could not save this result. "
            "Please try again."
        )









def show_ai_result(result, kind, title):
    """Display, download and save AI-generated results safely."""

    if not isinstance(result, str) or not result.strip():
        st.warning("No AI result is available to display.")
        return

    if not kind or not title:
        st.error("Unable to display this result because its details are missing.")
        return

    # Display the generated result.
    st.markdown(result)

    st.divider()

    # Download and save controls.
    col1, col2 = st.columns(2)

    safe_kind = str(kind).strip().replace(" ", "_")
    safe_title = str(title).strip().replace(" ", "_")

    with col1:
        st.download_button(
            "⬇️ Download",
            data=result,
            file_name=f"chefmate_{safe_kind}.txt",
            mime="text/plain",
            key=f"download_{safe_kind}_{safe_title}",
            use_container_width=True
        )

    with col2:
        st.button(
            "💾 Save this result",
            key=f"save_{safe_kind}_{safe_title}",
            on_click=save_item,
            args=(kind, title, result),
            use_container_width=True
        )


def page_home():
    # Dashboard statistics
    try:
        saved_count = conn.execute(
            "SELECT COUNT(*) FROM saved_items"
        ).fetchone()[0]

        pantry_count = conn.execute(
            "SELECT COUNT(*) FROM pantry"
        ).fetchone()[0]

    except (sqlite3.Error, NameError):
        saved_count = 0
        pantry_count = 0

    # ChefMate tools
    features = [
        ("🥘", "AI Recipe Generator", "Create personalized recipes using your ingredients.", "AI Recipe Generator", "Create"),
        ("📸", "Food Recognition", "Identify ingredients and prepared dishes from photos.", "Food & Ingredient Recognition", "Create"),
        ("🔄", "Ingredient Substitution", "Find practical alternatives for missing ingredients.", "Ingredient Substitution", "Create"),
        ("⚖️", "Recipe Scaling Calculator", "Adjust ingredient quantities for different servings.", "Recipe Scaling Calculator", "Create"),
        ("👩‍🍳", "AI Cooking Assistant", "Get cooking guidance and professional tips.", "AI Cooking Assistant", "Create"),
        ("🎨", "Food Plating Designer", "Discover creative food presentation concepts.", "Food Plating Designer", "Create"),
        ("🍽️", "Restaurant Menu Generator", "Design professional restaurant menus.", "Restaurant Menu Generator", "Business"),
        ("💰", "Food Cost Calculator", "Calculate recipe costs and selling prices.", "Food Cost Calculator", "Business"),
        ("🥗", "Nutrition Analyzer", "Explore estimated calories and nutritional values.", "Nutrition Analyzer", "Health & Planning"),
        ("📅", "AI Meal Planner", "Plan meals around your schedule and preferences.", "AI Meal Planner", "Health & Planning"),
        ("🌱", "Pantry & Food Waste Assistant", "Manage ingredients and reduce food waste.", "Pantry & Food Waste Assistant", "Manage"),
        ("🛒", "Shopping List Generator", "Create organized shopping lists.", "Shopping List Generator", "Manage"),
        ("💬", "Customer Review Analyzer", "Understand customer feedback and discover improvements.", "Customer Review Analyzer", "Business"),
        ("🌍", "International Cuisine Expert", "Explore global dishes, ingredients and traditions.", "International Cuisine Expert", "Learn"),
        ("📚", "Saved Results", "Find your saved recipes, plans and AI creations.", "Saved Results", "Manage"),
    ]

    # Welcome banner
    st.markdown("""
    <div class="hero">
        <div class="eyebrow">✦ YOUR PERSONAL AI KITCHEN</div>
        <h1>Cook smarter.<br>Eat better. Create more.</h1>
        <p>
            Welcome to ChefMate AI — your intelligent kitchen companion.
            Create personalized recipes, discover global flavours,
            organize your kitchen and bring your culinary ideas to life.
        </p>
    </div>
    """, unsafe_allow_html=True)

    # Dashboard statistics
    st.markdown("### Your Kitchen at a Glance")

    col1, col2, col3, col4 = st.columns(4)

    col1.metric("Kitchen Tools", len(features), "Available tools")
    col2.metric("Saved Creations", saved_count, "Your saved results")
    col3.metric("Pantry Ingredients", pantry_count, "Your inventory")

    try:
        ai_status = "Ready" if get_api_key() else "Setup needed"
    except Exception:
        ai_status = "Check configuration"

    col4.metric("AI Assistant", ai_status, "Gemini connection")

    st.divider()

    # Quick start
    st.markdown("### ✨ Quick Start")
    st.write("Jump straight into one of ChefMate's most useful tools.")

    col1, col2, col3 = st.columns(3)

    with col1:
        if st.button("🥘 Create a Recipe", key="home_quick_recipe", type="primary", use_container_width=True):
            st.session_state.page = "AI Recipe Generator"
            st.rerun()

    with col2:
        if st.button("📸 Recognize Food", key="home_quick_recognition", use_container_width=True):
            st.session_state.page = "Food & Ingredient Recognition"
            st.rerun()

    with col3:
        if st.button("📅 Plan My Meals", key="home_quick_mealplan", use_container_width=True):
            st.session_state.page = "AI Meal Planner"
            st.rerun()

    st.divider()

    # Search and category filters
    st.markdown("### 🔎 Explore ChefMate Tools")

    search = st.text_input(
        "Find a tool",
        placeholder="Search recipes, nutrition, costs, shopping...",
        key="home_tool_search"
    )

    selected_category = st.selectbox(
        "Browse by category",
        [
            "All Tools",
            "Create",
            "Business",
            "Health & Planning",
            "Manage",
            "Learn"
        ],
        key="home_tool_category"
    )

    filtered_features = [
        feature for feature in features
        if search.strip().lower() in (
            feature[1] + " " + feature[2] + " " + feature[3]
        ).lower()
        and (
            selected_category == "All Tools"
            or feature[4] == selected_category
        )
    ]

    st.caption(
        f"Showing {len(filtered_features)} of {len(features)} tools"
    )

    if not filtered_features:
        st.info("No matching tools found. Try another search or category.")

    else:
        for start in range(0, len(filtered_features), 3):
            cols = st.columns(3)

            for index, (col, feature) in enumerate(
                zip(cols, filtered_features[start:start + 3])
            ):
                icon, title, description, destination, category = feature

                # Unique key for every tool button
                button_key = f"home_tool_{start}_{index}_{destination}"

                with col:
                    with st.container(border=True):
                        st.markdown(f"## {icon} {title}")
                        st.caption(category)
                        st.write(description)

                        if st.button(
                            f"Open {title} →",
                            key=button_key,
                            use_container_width=True
                        ):
                            st.session_state.page = destination
                            st.rerun()

    # Closing section
    st.divider()

    st.markdown("""
    <div style="
        background:#edf3ed;
        padding:22px;
        border-radius:14px;
        text-align:center;
    ">
        <div style="font-size:2rem;">🌿</div>
        <h3 style="color:#174c3c;">
            Your kitchen. Your creativity. Your ChefMate.
        </h3>
        <p style="color:#52675b;">
            Make cooking simpler, explore new ideas and enjoy
            creating something delicious every day.
        </p>
    </div>
    """, unsafe_allow_html=True)


def page_recipe():
    st.header("🥘 AI Recipe Studio")
    st.write(
        "Transform your ingredients into delicious, personalized recipes."
    )

    with st.form("recipe_form"):
        st.subheader("Your recipe preferences")

        ingredients = st.text_area(
            "🥬 Available ingredients",
            placeholder="e.g. chicken, rice, onions, tomatoes, coconut milk"
        )

        col1, col2 = st.columns(2)

        with col1:
            cuisine = st.selectbox(
                "🌍 Cuisine",
                [
                    "Any", "Sri Lankan", "Indian", "Italian",
                    "Chinese", "Japanese", "Thai", "Mexican",
                    "Mediterranean", "French"
                ]
            )

            difficulty = st.selectbox(
                "👩‍🍳 Cooking difficulty",
                ["Easy", "Medium", "Advanced"]
            )

            servings = st.number_input(
                "🍽️ Number of servings",
                min_value=1,
                max_value=30,
                value=2,
                step=1
            )

        with col2:
            cooking_method = st.selectbox(
                "🔥 Cooking method",
                [
                    "Any method",
                    "Stovetop",
                    "Oven",
                    "Air fryer",
                    "Grilling",
                    "Steaming",
                    "No-cook"
                ]
            )

            minutes = st.slider(
                "⏱️ Maximum cooking time",
                10, 180, 45
            )

            budget = st.text_input(
                "💰 Budget (optional)",
                placeholder="e.g. LKR 1500"
            )

        diet = st.text_input(
            "🥗 Dietary requirements or allergies",
            placeholder="e.g. vegetarian, dairy-free, peanut allergy"
        )

        extra = st.text_area(
            "✨ Additional preferences (optional)",
            placeholder="e.g. spicy, high protein, less oil..."
        )

        submitted = st.form_submit_button(
            "✨ Create my personalized recipe",
            type="primary",
            use_container_width=True
        )

    if not submitted:
        return

    # Validate user input.
    ingredients = ingredients.strip()

    if not ingredients:
        st.warning("Please enter at least one ingredient.")
        return

    if len(ingredients) > 5000:
        st.warning(
            "Your ingredient list is too long. "
            "Please shorten it to 5,000 characters or fewer."
        )
        return

    if len(diet) > 500:
        st.warning(
            "Please shorten your dietary requirements to 500 characters."
        )
        return

    if len(extra) > 1500:
        st.warning(
            "Please shorten your additional instructions."
        )
        return

    if len(budget) > 100:
        st.warning("Please enter a shorter budget description.")
        return

    prompt = f"""
You are ChefMate AI, an expert professional chef.

Create one original, practical and delicious recipe.

AVAILABLE INGREDIENTS:
{ingredients}

CUISINE: {cuisine}
DIFFICULTY: {difficulty}
SERVINGS: Exactly {servings} people
COOKING METHOD: {cooking_method}
MAXIMUM COOKING TIME: {minutes} minutes
BUDGET: {budget or 'Not specified'}
DIETARY REQUIREMENTS / ALLERGIES: {diet or 'Not specified'}
ADDITIONAL PREFERENCES: {extra or 'None'}

RECIPE REQUIREMENTS:

1. Create an attractive recipe title.
2. Explain the dish in a short introduction.
3. Give preparation, cooking and total time.
4. State the difficulty level.
5. Provide ingredient quantities for exactly {servings} people.
6. Identify ingredients that must be purchased.
7. Give numbered, detailed cooking instructions.
8. Include professional chef tips.
9. Suggest suitable substitutions.
10. Mention likely allergens.
11. Include serving and presentation suggestions.
12. Respect dietary requirements and allergies.
13. Never claim a recipe is allergy-safe without checking
    product labels and cross-contamination risks.
14. Respect the requested cooking method, budget and time
    as closely as possible.
15. Clearly mention any assumptions.

Use attractive, well-organized Markdown.
"""

    with st.spinner("👨‍🍳 ChefMate is creating your recipe..."):
        result = ask_gemini(prompt)

    if result:
        st.success("Your personalized recipe is ready!")

        show_ai_result(
            result,
            "recipe",
            "Personalized recipe"
        )




def page_recognition():
    st.header("🥑 AI Food & Ingredient Recognition")
    st.write(
        "Upload a food photo and let ChefMate AI identify "
        "ingredients, understand dishes and suggest cooking ideas."
    )

    st.subheader("📸 Upload your food image")

    uploaded = st.file_uploader(
        "Choose a food or ingredient photo",
        type=["jpg", "jpeg", "png", "webp"],
        help="Upload a clear, well-lit image for better identification."
    )

    if uploaded is None:
        st.info(
            "Upload a photo of vegetables, fruits, spices, "
            "raw ingredients or a prepared dish to get started."
        )

        st.markdown("### What ChefMate can help identify")
        col1, col2, col3 = st.columns(3)

        with col1:
            st.write("🥕 **Ingredients**")
            st.caption("Vegetables, fruits and herbs")

        with col2:
            st.write("🍛 **Prepared dishes**")
            st.caption("Meals and possible components")

        with col3:
            st.write("🧂 **Food items**")
            st.caption("Spices, grains and other foods")

        return

    st.image(
        uploaded,
        caption="Your uploaded food image",
        use_container_width=True
    )

    st.divider()
    st.subheader("🔍 Choose your analysis")

    mode = st.radio(
        "What would you like ChefMate to identify?",
        [
            "Identify ingredients",
            "Identify a prepared dish",
            "Both"
        ],
        horizontal=False
    )

    extra = st.text_area(
        "Additional question (optional)",
        placeholder=(
            "e.g. How can I cook these ingredients? "
            "How should I store them?"
        )
    )

    analyse = st.button(
        "🔍 Analyse my food image",
        type="primary",
        use_container_width=True
    )

    
    if analyse:
        if len(extra.strip()) > 1000:
            st.warning("Please keep your additional question under 1000 characters.")
            return

        if uploaded.size > 10 * 1024 * 1024:
            st.warning("Please upload an image smaller than 10 MB.")
            return

        if mode == "Identify ingredients":
            analysis_focus = """
            Identify the visible food ingredients.

            For each likely ingredient:
            - Common name.
            - Possible alternative names.
            - Visible characteristics.
            - Confidence level: High, Medium or Low.
            - Approximate quantity only if visually reasonable.

            Do not invent ingredients that cannot be seen.
            """

        elif mode == "Identify a prepared dish":
            analysis_focus = """
            Identify the likely prepared dish.

            Include:
            - Likely dish name.
            - Cuisine or regional origin, if recognizable.
            - Visible ingredients and components.
            - Cooking method, if reasonably identifiable.
            - Appearance, texture and presentation.
            - Confidence level and uncertainties.

            Do not claim exact ingredients or cooking methods
            when they cannot be determined from the image.
            """

        else:
            analysis_focus = """
            Identify both the visible ingredients and any
            prepared dishes.

            Explain:
            - Likely food and ingredient names.
            - Visible characteristics.
            - Possible dish components.
            - Confidence level for each identification.
            - Any uncertainty in the analysis.
            """

        prompt = f"""
You are ChefMate AI, a professional chef and food
identification assistant.

Carefully analyse the uploaded food photograph.

ANALYSIS TYPE:
{mode}

ANALYSIS INSTRUCTIONS:
{analysis_focus}

ADDITIONAL USER QUESTION:
{extra or "No additional question."}

PROVIDE THE RESULTS IN THIS FORMAT:

# 1. Food Image Overview
Describe what is visibly present in the image.

# 2. Food and Ingredient Identification
List the likely food items and their confidence levels.
Clearly distinguish visual observations from guesses.

# 3. Estimated Quantities
Provide approximate quantities only when the image
allows a reasonable visual estimate.
Explain that exact weights cannot be determined from
a photograph alone.

# 4. Freshness and Appearance
Describe visible signs of freshness or deterioration,
if any.
Do not declare food safe or unsafe based only on an image.

# 5. Suggested Recipes
Suggest three practical dishes based on the ingredients
that can actually be identified.
List any additional ingredients required.

# 6. Storage Recommendations
Give general storage suggestions for the identified foods.

# 7. Preparation Tips
Suggest suitable preparation methods where relevant.

# 8. Answer to the Additional Question
Answer the user's question if one was provided.

IMPORTANT:
- Never invent unseen ingredients.
- Clearly communicate uncertainty.
- Do not claim allergy safety.
- Do not guarantee food freshness or food safety.
- Use clear, professional Markdown.
"""

        with st.spinner(
            "👨‍🍳 ChefMate is carefully analysing your image..."
        ):
            result = ask_gemini(prompt, uploaded)

        if result:
            st.success("Food image analysis completed!")
            show_ai_result(
                result,
                "image_analysis",
                "Food image analysis"
            )


        elif mode == "Identify a prepared dish":
            analysis_focus = """
            Identify the likely prepared dish.

            Include:
            - Likely dish name.
            - Cuisine or regional origin, if recognizable.
            - Visible ingredients and components.
            - Cooking method, if reasonably identifiable.
            - Appearance, texture and presentation.
            - Confidence level and uncertainties.

            Do not claim exact ingredients or cooking methods
            when they cannot be determined from the image.
            """

        else:
            analysis_focus = """
            Identify both the visible ingredients and any
            prepared dishes.

            Explain:
            - Likely food and ingredient names.
            - Visible characteristics.
            - Possible dish components.
            - Confidence level for each identification.
            - Any uncertainty in the analysis.
            """

        prompt = f"""
You are ChefMate AI, a professional chef and food
identification assistant.

Carefully analyse the uploaded food photograph.

ANALYSIS TYPE:
{mode}

ANALYSIS INSTRUCTIONS:
{analysis_focus}

ADDITIONAL USER QUESTION:
{extra or "No additional question."}

PROVIDE THE RESULTS IN THIS FORMAT:

# 1. Food Image Overview
Describe what is visibly present in the image.

# 2. Food and Ingredient Identification
List the likely food items and their confidence levels.
Clearly distinguish visual observations from guesses.

# 3. Estimated Quantities
Provide approximate quantities only when the image
allows a reasonable visual estimate.
Explain that exact weights cannot be determined from
a photograph alone.

# 4. Freshness and Appearance
Describe visible signs of freshness or deterioration,
if any.
Do not declare food safe or unsafe based only on an image.
Explain that smell, storage history and physical inspection
may also be necessary.

# 5. Suggested Recipes
Suggest three practical dishes based on the ingredients
that can actually be identified.
List any additional ingredients required.

# 6. Storage Recommendations
Give general storage suggestions for the identified foods.
Mention that storage requirements depend on food type
and its condition.

# 7. Preparation Tips
Suggest suitable washing, cutting, preparation or cooking
methods where relevant.

# 8. Answer to the Additional Question
Answer the user's question if one was provided.

IMPORTANT:
- Never invent unseen ingredients.
- Clearly communicate uncertainty.
- Do not claim allergy safety.
- Do not guarantee food freshness or food safety.
- Use clear, professional and organized Markdown.
- Make the recommendations practical.
"""

        with st.spinner(
            "👨‍🍳 ChefMate is carefully analysing your image..."
        ):
            result = ask_gemini(prompt, uploaded)

        if result:
            st.success("Food image analysis completed!")

            show_ai_result(
                result,
                "image_analysis",
                "Food image analysis"
            )



def page_substitution():
    st.header("🔄 AI Ingredient Substitution")
    st.write(
        "Find practical alternatives for missing ingredients, "
        "dietary needs and creative cooking."
    )

    with st.form("substitution_form"):
        st.subheader("Tell ChefMate what you need")

        ingredient = st.text_input(
            "Ingredient to replace",
            placeholder="e.g. Butter, eggs, coconut milk"
        )

        col1, col2 = st.columns(2)

        with col1:
            quantity = st.text_input(
                "Original quantity",
                placeholder="e.g. 100 g, 1 cup, 2 tablespoons"
            )

            recipe_type = st.selectbox(
                "Type of recipe",
                [
                    "General cooking",
                    "Baking",
                    "Dessert",
                    "Curry",
                    "Sauce",
                    "Soup",
                    "Salad",
                    "Other"
                ]
            )

        with col2:
            reason = st.selectbox(
                "Reason for substitution",
                [
                    "Ingredient unavailable",
                    "Food allergy",
                    "Dietary preference",
                    "Health-conscious choice",
                    "Lower-cost alternative",
                    "Different flavour",
                    "Other"
                ]
            )

            servings = st.number_input(
                "Number of servings",
                min_value=1,
                max_value=30,
                value=2
            )

        dietary = st.text_input(
            "Dietary restrictions or allergies",
            placeholder="e.g. vegan, dairy-free, peanut allergy"
        )

        available = st.text_area(
            "Ingredients available in your kitchen (optional)",
            placeholder="e.g. coconut milk, yoghurt, olive oil, bananas"
        )

        extra = st.text_area(
            "Additional information (optional)",
            placeholder="e.g. This is for a chocolate cake..."
        )

        submit = st.form_submit_button(
            "✨ Find the best substitutes",
            type="primary",
            use_container_width=True
        )

    if submit:
        if not ingredient.strip():
            st.warning("Please enter the ingredient you want to replace.")
            return

        prompt = f"""
You are ChefMate AI, an expert professional chef,
food scientist and ingredient substitution specialist.

Find suitable substitutes for the following ingredient.

ORIGINAL INGREDIENT:
{ingredient}

ORIGINAL QUANTITY:
{quantity or "Not specified"}

RECIPE TYPE:
{recipe_type}

REASON FOR SUBSTITUTION:
{reason}

NUMBER OF SERVINGS:
{servings}

DIETARY RESTRICTIONS AND ALLERGIES:
{dietary or "None specified"}

AVAILABLE INGREDIENTS:
{available or "Not specified"}

ADDITIONAL INFORMATION:
{extra or "None specified"}

YOUR TASK:

Recommend the best practical substitutes.

Use this output structure:

# 1. Best Replacement
Identify the most suitable substitute and explain why.

# 2. Alternative Substitutes
Recommend up to five alternatives where appropriate.

For each alternative provide:
- Ingredient name.
- Replacement quantity.
- Taste differences.
- Texture differences.
- How it affects the final dish.
- Whether any preparation changes are needed.

# 3. Quantity Conversion
Explain the replacement ratio clearly.

If the original quantity is supplied, calculate
the suggested quantity for that recipe.
Do not invent an original quantity if one is missing.

# 4. Best Choice for This Recipe
Explain which alternative works best for {recipe_type}.

# 5. Budget-Friendly Options
Suggest affordable alternatives where practical.
Prefer commonly available Sri Lankan ingredients
when appropriate.

# 6. Cooking Adjustments
Explain any changes to cooking time, temperature,
moisture or mixing technique that may be necessary.

# 7. Allergy and Dietary Safety
Clearly identify relevant allergens.
Do not describe an alternative as allergy-safe without
checking ingredients, labels and cross-contamination.
Avoid recommending the restricted ingredient.

IMPORTANT:
- Substitutes must be realistic and practical.
- Explain when a substitute will change the final result.
- Do not assume every substitute works in every recipe.
- Keep measurements clear.
- Do not invent nutritional or cost figures.
- Use professional, organized Markdown.
"""

        with st.spinner(
            "👨‍🍳 ChefMate is finding the best ingredient alternatives..."
        ):
            result = ask_gemini(prompt)

        if result:
            st.success("Your ingredient substitutions are ready!")

            show_ai_result(
                result,
                "substitution",
                f"Substitutes for {ingredient.strip()}"
            )



def page_scaling():
    st.header("⚖️ Smart Recipe Scaling Calculator")
    st.write(
        "Instantly adjust ingredient quantities when cooking "
        "for more or fewer people."
    )

    st.subheader("🍽️ Serving adjustments")

    col1, col2 = st.columns(2)

    with col1:
        original_servings = st.number_input(
            "Original recipe servings",
            min_value=1,
            max_value=1000,
            value=4
        )

    with col2:
        desired_servings = st.number_input(
            "Desired servings",
            min_value=1,
            max_value=1000,
            value=2
        )

    multiplier = desired_servings / original_servings

    st.divider()

    st.subheader("📊 Scaling summary")

    a, b, c = st.columns(3)

    a.metric("Original servings", int(original_servings))
    b.metric("New servings", int(desired_servings))
    c.metric("Scaling multiplier", f"{multiplier:.2f}x")

    if multiplier > 1:
        st.success(
            f"Your recipe quantities will increase by "
            f"{(multiplier - 1) * 100:.1f}%."
        )
    elif multiplier < 1:
        st.info(
            f"Your recipe quantities will decrease by "
            f"{(1 - multiplier) * 100:.1f}%."
        )
    else:
        st.info("Your original and desired serving sizes are identical.")

    st.divider()

    st.subheader("🥕 Enter your recipe ingredients")

    st.caption(
        "Enter the quantity as a number and select its unit. "
        "For ingredients without a unit, choose pieces."
    )

    unit_options = [
        "g",
        "kg",
        "ml",
        "L",
        "cup",
        "tablespoon",
        "teaspoon",
        "piece",
        "pinch",
        "clove",
        "slice",
        "Other"
    ]

    if "scaling_ingredients" not in st.session_state:
        st.session_state.scaling_ingredients = [
            {"name": "", "quantity": 1.0, "unit": "g"}
        ]

    with st.form("scaling_ingredients_form"):
        updated_ingredients = []

        for index, item in enumerate(
            st.session_state.scaling_ingredients
        ):
            st.markdown(f"**Ingredient {index + 1}**")

            col1, col2, col3 = st.columns([2, 1, 1])

            with col1:
                name = st.text_input(
                    "Ingredient",
                    value=item["name"],
                    key=f"scale_name_{index}"
                )

            with col2:
                quantity = st.number_input(
                    "Quantity",
                    min_value=0.0,
                    value=float(item["quantity"]),
                    key=f"scale_qty_{index}"
                )

            with col3:
                unit = st.selectbox(
                    "Unit",
                    unit_options,
                    index=unit_options.index(item["unit"])
                    if item["unit"] in unit_options else 0,
                    key=f"scale_unit_{index}"
                )

            updated_ingredients.append(
                {
                    "name": name,
                    "quantity": quantity,
                    "unit": unit
                }
            )

        add_ingredient = st.form_submit_button(
            "➕ Add another ingredient"
        )

        calculate = st.form_submit_button(
            "🧮 Calculate scaled recipe",
            type="primary",
            use_container_width=True
        )

    if add_ingredient:
        st.session_state.scaling_ingredients = (
            updated_ingredients
            + [{"name": "", "quantity": 1.0, "unit": "g"}]
        )
        st.rerun()

    if calculate:
        st.session_state.scaling_ingredients = updated_ingredients

        valid_ingredients = [
            item for item in updated_ingredients
            if item["name"].strip()
        ]

        if not valid_ingredients:
            st.warning("Please enter at least one ingredient.")
            return

        scaled_results = []

        for item in valid_ingredients:
            new_quantity = item["quantity"] * multiplier

            scaled_results.append(
                {
                    "name": item["name"].strip(),
                    "original": item["quantity"],
                    "scaled": new_quantity,
                    "unit": item["unit"]
                }
            )

        st.session_state.scaled_recipe_results = {
            "ingredients": scaled_results,
            "original_servings": int(original_servings),
            "desired_servings": int(desired_servings),
            "multiplier": multiplier
        }

    results = st.session_state.get("scaled_recipe_results")

    if results:
        st.divider()
        st.subheader("✅ Your Scaled Recipe")

        st.write(
            f"**Servings:** {results['original_servings']} "
            f"→ {results['desired_servings']}"
        )

        st.write(
            f"**Multiplier:** {results['multiplier']:.2f}x"
        )

        display_rows = []

        for item in results["ingredients"]:
            display_rows.append(
                {
                    "Ingredient": item["name"],
                    "Original Quantity": (
                        f"{item['original']:g} {item['unit']}"
                    ),
                    "New Quantity": (
                        f"{item['scaled']:.3f}".rstrip("0").rstrip(".")
                        + f" {item['unit']}"
                    )
                }
            )

        st.dataframe(
            display_rows,
            use_container_width=True,
            hide_index=True
        )

        recipe_text = (
            "# Scaled Recipe\n\n"
            f"Original servings: {results['original_servings']}\n\n"
            f"New servings: {results['desired_servings']}\n\n"
            f"Scaling multiplier: {results['multiplier']:.2f}x\n\n"
            "## Ingredients\n"
        )

        for item in results["ingredients"]:
            recipe_text += (
                f"- {item['name']}: "
                f"{item['scaled']:.3f} {item['unit']}\n"
            )

        st.download_button(
            "⬇️ Download scaled recipe",
            data=recipe_text,
            file_name="chefmate_scaled_recipe.txt",
            mime="text/plain",
            use_container_width=True
        )

        if st.button(
            "💾 Save scaled recipe",
            type="primary",
            use_container_width=True
        ):
            save_item(
                "scaled_recipe",
                f"Scaled recipe for {results['desired_servings']} servings",
                recipe_text
            )
            st.success("Scaled recipe saved successfully!")

        st.caption(
            "Note: Mathematical scaling is exact for the entered "
            "quantities. Cooking times, seasoning, pan sizes and "
            "leavening agents may require practical adjustments."
        )



def page_assistant():
    st.header("👨‍🍳 ChefMate AI Cooking Assistant")
    st.write(
        "Your personal kitchen companion for cooking advice, "
        "recipe guidance, food preparation and troubleshooting."
    )

    if "chef_chat_history" not in st.session_state:
        st.session_state.chef_chat_history = []

    st.subheader("💬 Ask ChefMate")

    # Quick question suggestions
    st.caption("Try asking one of these questions:")

    suggestions = [
        "How do I make soft and fluffy rice?",
        "Why is my curry too salty?",
        "How can I make chicken more tender?",
        "How do I prepare a traditional Sri Lankan curry?"
    ]

    cols = st.columns(2)

    for index, suggestion in enumerate(suggestions):
        with cols[index % 2]:
            if st.button(
                suggestion,
                key=f"chef_suggestion_{index}",
                use_container_width=True
            ):
                st.session_state.chef_chat_question = suggestion

    st.divider()

    # Display conversation history
    for message in st.session_state.chef_chat_history:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    # Chat input
    question = st.chat_input(
        "Ask anything about cooking, ingredients or recipes..."
    )

    if not question:
        question = st.session_state.pop(
            "chef_chat_question",
            None
        )

    if question:
        st.session_state.chef_chat_history.append(
            {
                "role": "user",
                "content": question
            }
        )

        with st.chat_message("user"):
            st.markdown(question)

        # Build conversation context
        conversation = []

        for message in st.session_state.chef_chat_history[-10:]:
            conversation.append(
                f"{message['role'].upper()}: {message['content']}"
            )

        conversation_text = "\n\n".join(conversation)

        prompt = f"""
You are ChefMate AI, an expert professional chef,
cooking instructor and friendly kitchen assistant.

Your job is to help users cook confidently and safely.

CONVERSATION:
{conversation_text}

INSTRUCTIONS:

1. Answer the user's latest question directly.
2. Remember relevant details from earlier messages.
3. Give clear, practical, step-by-step instructions
   when the user asks how to cook something.
4. Explain cooking techniques in beginner-friendly language.
5. Suggest ingredient alternatives when appropriate.
6. Include approximate cooking times and temperatures
   only when reliable and relevant.
7. Consider Sri Lankan ingredients and cooking methods
   where appropriate.
8. Help troubleshoot common cooking problems.
9. Explain why a cooking mistake may have happened
   and how to correct it.
10. Use clear headings and organized Markdown.
11. Ask a brief clarification only when essential.

FOOD SAFETY:
- Give safe food handling and storage advice.
- Do not recommend eating spoiled food.
- Give reliable safe internal cooking temperatures
  when relevant.
- Never guarantee safety from appearance or smell alone.
- Be careful with food allergies and cross-contamination.
- Do not invent scientific or nutritional facts.

STYLE:
- Friendly, knowledgeable and encouraging.
- Practical rather than unnecessarily complicated.
- Use ingredient quantities and numbered instructions
  where useful.
- Adapt explanations to the user's experience level.

Answer the latest user message.
"""

        with st.chat_message("assistant"):
            with st.spinner("👨‍🍳 ChefMate is thinking..."):
                result = ask_gemini(prompt)

            if result:
                st.markdown(result)

                st.session_state.chef_chat_history.append(
                    {
                        "role": "assistant",
                        "content": result
                    }
                )

                if st.button(
                    "💾 Save this cooking advice",
                    key=f"save_chef_chat_{len(st.session_state.chef_chat_history)}"
                ):
                    save_item(
                        "cooking_assistant",
                        "ChefMate Cooking Advice",
                        f"Question:\n{question}\n\nAnswer:\n{result}"
                    )
                    st.success("Cooking advice saved successfully!")

    st.divider()

    col1, col2 = st.columns(2)

    with col1:
        if st.button(
            "🗑️ Clear conversation",
            use_container_width=True
        ):
            st.session_state.chef_chat_history = []
            st.session_state.pop("chef_chat_question", None)
            st.rerun()

    with col2:
        st.caption("Your conversation stays in this active app session.")



def page_plating():
    st.header("🎨 AI Food Plating Designer")
    st.write(
        "Transform everyday dishes into elegant, professional "
        "restaurant-style presentations."
    )

    with st.form("plating"):
        st.subheader("Design your presentation")

        dish = st.text_input(
            "Dish name",
            placeholder="e.g. Chicken fried rice"
        )

        style = st.selectbox(
            "Presentation style",
            [
                "Fine dining",
                "Modern casual",
                "Rustic",
                "Minimalist",
                "Traditional"
            ]
        )

        plate = st.selectbox(
            "Preferred plate",
            [
                "Matte black porcelain",
                "White ceramic",
                "Deep bowl",
                "Modern coupe plate",
                "Rustic serving plate",
                "Chef's choice"
            ]
        )

        occasion = st.selectbox(
            "Occasion",
            [
                "Restaurant service",
                "Special dinner",
                "Wedding or celebration",
                "Food photography",
                "Everyday dining"
            ]
        )

        equipment = st.text_input(
            "Available plates and garnishes (optional)",
            placeholder="e.g. Microgreens, tomato, sesame seeds"
        )

        submit = st.form_submit_button(
            "✨ Design my plating",
            type="primary"
        )

    if submit:
        if not dish.strip():
            st.warning("Please enter a dish name.")
            return

        prompt = f"""
        Act as an expert professional chef and food presentation designer.

        Create a detailed, practical plating concept for: {dish}

        Presentation style: {style}
        Preferred plate: {plate}
        Occasion: {occasion}
        Available equipment and garnishes:
        {equipment or 'Not specified'}

        Structure your answer using these sections:

        1. Recommended Plate Type and Colour
        2. Food Arrangement and Positioning
        3. Height and Visual Balance
        4. Sauce Placement and Techniques
        5. Suitable Edible Garnishes
        6. Colour and Texture Balance
        7. Step-by-Step Plating Instructions
        8. Professional Chef Tips
        9. Final Presentation Checklist

        Make the design realistic, attractive, achievable
        and suitable for the selected occasion.

        Use edible ingredients and avoid impractical decorations.
        """

        with st.spinner("Creating your professional plating design..."):
            result = ask_gemini(prompt)

        if result:
            show_ai_result(
                result,
                "plating",
                f"Plating design - {dish}"
            )


def page_menu():
    st.header("🍽️ AI Restaurant Menu Generator")
    st.write(
        "Create attractive, commercially thoughtful restaurant menus "
        "designed around your cuisine, customers and budget."
    )

    with st.form("menu"):
        st.subheader("Restaurant information")

        restaurant = st.text_input(
            "Restaurant name",
            placeholder="e.g. The Green Table"
        )

        concept = st.selectbox(
            "Restaurant concept",
            [
                "Fine dining",
                "Casual dining",
                "Family restaurant",
                "Cafe and bistro",
                "Fast casual",
                "Street food",
                "Hotel restaurant",
                "Cloud kitchen"
            ]
        )

        col1, col2 = st.columns(2)

        with col1:
            cuisine = st.selectbox(
                "Cuisine type",
                [
                    "Sri Lankan",
                    "Fusion",
                    "Italian",
                    "Indian",
                    "Chinese",
                    "Japanese",
                    "Thai",
                    "Mediterranean",
                    "International",
                    "Other"
                ]
            )

        with col2:
            audience = st.selectbox(
                "Target customers",
                [
                    "General customers",
                    "Families",
                    "Young professionals",
                    "Tourists",
                    "Premium customers",
                    "Students",
                    "Health-conscious customers"
                ]
            )

        st.subheader("Menu preferences")

        col3, col4 = st.columns(2)

        with col3:
            menu_type = st.selectbox(
                "Menu type",
                [
                    "Full restaurant menu",
                    "Breakfast menu",
                    "Lunch menu",
                    "Dinner menu",
                    "Cafe menu",
                    "Dessert menu",
                    "Beverage menu",
                    "Special occasion menu"
                ]
            )

        with col4:
            count = st.slider(
                "Number of menu items",
                min_value=5,
                max_value=30,
                value=15
            )

        budget = st.text_input(
            "Target price range",
            placeholder="e.g. LKR 500–2,000 or budget-friendly"
        )

        dietary = st.multiselect(
            "Dietary options to include",
            [
                "Vegetarian",
                "Vegan",
                "Gluten-free",
                "Dairy-free",
                "High-protein",
                "Low-carb",
                "Halal-friendly"
            ]
        )

        include_drinks = st.checkbox(
            "Include beverages",
            value=True
        )

        extra = st.text_area(
            "Additional instructions (optional)",
            placeholder="e.g. Include Sri Lankan local ingredients, "
                        "seasonal dishes and signature specialties."
        )

        submit = st.form_submit_button(
            "✨ Generate professional menu",
            type="primary"
        )

    if submit:
        prompt = f"""
        Act as an experienced restaurant consultant,
        executive chef and professional menu developer.

        Create a complete, attractive restaurant menu.

        RESTAURANT DETAILS
        Restaurant: {restaurant or 'New restaurant'}
        Concept: {concept}
        Cuisine: {cuisine}
        Target customers: {audience}
        Menu type: {menu_type}
        Target price range: {budget or 'Not specified'}
        Number of menu items: {count}
        Dietary options: {', '.join(dietary) if dietary else 'No specific requirement'}
        Include beverages: {include_drinks}
        Additional instructions: {extra or 'None'}

        MENU REQUIREMENTS

        1. Create a professional restaurant menu title.
        2. Organize dishes into suitable categories.
        3. Include the requested number of food menu items.
        4. Give every dish an attractive name.
        5. Write appealing but concise descriptions.
        6. Identify vegetarian, vegan and other dietary options
           only when the ingredients genuinely qualify.
        7. Include allergen warnings where relevant.
        8. Recommend signature dishes.
        9. Include beverages if requested.
        10. Suggest appropriate menu organization and presentation.

        PRICING
        - Only suggest indicative prices when sufficient location
          and budget context is available.
        - Do not claim suggested prices are verified market prices.
        - If pricing information is insufficient, use
          "Price to be determined" instead of inventing prices.

        CHEF AND BUSINESS RECOMMENDATIONS
        Finish with:
        - Three recommended signature dishes.
        - A brief explanation of menu balance.
        - Suggestions for profitable menu combinations.
        - Ingredients that can be shared between dishes
          to reduce waste.

        Make the result polished, realistic and commercially useful.
        """

        with st.spinner("Developing your restaurant menu..."):
            result = ask_gemini(prompt)

        if result:
            show_ai_result(
                result,
                "menu",
                f"{restaurant or cuisine} restaurant menu"
            )


def page_cost():
    st.header("💰 Food Cost & Profitability Calculator")
    st.write(
        "Calculate recipe costs, portion costs, selling prices "
        "and estimated restaurant profitability."
    )

    with st.form("cost"):
        st.subheader("1. Ingredient costs")

        raw = st.text_area(
            "Enter ingredient and total recipe cost (one per line)",
            placeholder=(
                "Chicken, 800\n"
                "Rice, 150\n"
                "Vegetables, 250\n"
                "Coconut milk, 200"
            ),
            height=160
        )

        currency = st.selectbox(
            "Currency",
            ["LKR", "USD", "EUR", "GBP", "INR"]
        )

        st.subheader("2. Recipe information")

        col1, col2 = st.columns(2)

        with col1:
            portions = st.number_input(
                "Number of portions",
                min_value=1,
                max_value=10000,
                value=4
            )

        with col2:
            target_pct = st.slider(
                "Target food-cost percentage",
                min_value=10,
                max_value=80,
                value=30
            )

        st.subheader("3. Additional costs")

        col3, col4 = st.columns(2)

        with col3:
            labour = st.number_input(
                "Labour cost per recipe",
                min_value=0.0,
                value=0.0,
                step=50.0
            )

            packaging = st.number_input(
                "Packaging cost per portion",
                min_value=0.0,
                value=0.0,
                step=10.0
            )

        with col4:
            overhead = st.number_input(
                "Other overhead cost per recipe",
                min_value=0.0,
                value=0.0,
                step=50.0
            )

            selling_input = st.number_input(
                "Actual selling price per portion (optional)",
                min_value=0.0,
                value=0.0,
                step=50.0
            )

        submit = st.form_submit_button(
            "📊 Analyze food costs",
            type="primary",
            use_container_width=True
        )

    if submit:
        if not raw.strip():
            st.warning("Please enter your ingredient costs.")
            return

        items = []
        errors = []

        
        import re
        import math

        items = []
        errors = []

        for line_number, line in enumerate(raw.splitlines(), start=1):
            line = line.strip()

            if not line:
                continue

            # Ignore common headings
            if line.lower() in [
                "ingredient cost (lkr)",
                "ingredient costs",
                "ingredient cost",
                "ingredients",
                "ingredient"
            ]:
                continue

            try:
                # Accept: Chicken, 800
                # Accept: Chicken 800
                match = re.match(
                    r"^(.+?)(?:\s*,\s*|\s+)(\d+(?:\.\d+)?)$",
                    line
                )

                if not match:
                    raise ValueError("Invalid format")

                name = match.group(1).strip()
                value = float(match.group(2))

                if not name or value < 0 or not math.isfinite(value):
                    raise ValueError("Invalid ingredient cost")

                items.append((name, value))

            except ValueError:
                errors.append(f"Line {line_number}: {line}")

        if errors:
            st.warning("These entries could not be calculated:")
            for error in errors:
                st.write(f"• {error}")

        if not items:
            st.error(
                "Please enter at least one valid ingredient and cost."
            )
            return

        ingredient_total = sum(value for _, value in items)
        packaging_total = packaging * portions

        additional_total = labour + overhead + packaging_total

        recipe_total = ingredient_total + labour + overhead
        full_total = recipe_total + packaging_total

        ingredient_per_portion = ingredient_total / portions
        full_cost_per_portion = full_total / portions

        suggested_price = (
            ingredient_per_portion / (target_pct / 100)
        )

        full_cost_suggested_price = (
            full_cost_per_portion / (target_pct / 100)
        )

        st.session_state["latest_cost_report"] = {
            "currency": currency,
            "items": items,
            "portions": portions,
            "ingredient_total": ingredient_total,
            "recipe_total": recipe_total,
            "full_total": full_total,
            "cost_per_portion": full_cost_per_portion,
            "target_pct": target_pct,
            "suggested_price": suggested_price,
            "full_cost_suggested_price": full_cost_suggested_price,
            "labour": labour,
            "overhead": overhead,
            "packaging": packaging,
            "actual_price": selling_input
        }

        st.divider()
        st.subheader("📋 Ingredient breakdown")

        import pandas as pd

        cost_data = pd.DataFrame(
            [
                {
                    "Ingredient": name,
                    f"Cost ({currency})": value
                }
                for name, value in items
            ]
        )

        st.dataframe(
            cost_data,
            use_container_width=True,
            hide_index=True
        )

        st.divider()
        st.subheader("📊 Cost summary")

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Ingredient cost",
            f"{currency} {ingredient_total:,.2f}"
        )

        col2.metric(
            "Total recipe cost",
            f"{currency} {recipe_total:,.2f}"
        )

        col3.metric(
            "Full cost per portion",
            f"{currency} {full_cost_per_portion:,.2f}"
        )

        st.subheader("💵 Selling price recommendations")

        col4, col5 = st.columns(2)

        col4.metric(
            "Price at ingredient target",
            f"{currency} {suggested_price:,.2f}"
        )

        col5.metric(
            "Price including entered costs",
            f"{currency} {full_cost_suggested_price:,.2f}"
        )

        st.caption(
            "The first price uses ingredient cost only. "
            "The second uses ingredient, labour, overhead and packaging costs."
        )

        if selling_input > 0:
            actual_profit = selling_input - full_cost_per_portion

            actual_margin = (
                actual_profit / selling_input * 100
            )

            actual_food_cost = (
                ingredient_per_portion / selling_input * 100
            )

            st.divider()
            st.subheader("📈 Actual selling price analysis")

            a, b, c = st.columns(3)

            a.metric(
                "Gross profit per portion",
                f"{currency} {actual_profit:,.2f}"
            )

            b.metric(
                "Gross margin",
                f"{actual_margin:.1f}%"
            )

            c.metric(
                "Ingredient food cost",
                f"{actual_food_cost:.1f}%"
            )

            if actual_profit < 0:
                st.error(
                    "Your selling price is below the entered full cost."
                )
            elif actual_food_cost <= target_pct:
                st.success(
                    "Your ingredient food-cost percentage meets "
                    "your target."
                )
            else:
                st.warning(
                    "Your ingredient food-cost percentage is above "
                    "your target. Consider reviewing your recipe "
                    "costs or selling price."
                )

        st.divider()
        st.subheader("📥 Download costing report")

        report_lines = [
            "CHEFMATE AI - FOOD COST REPORT",
            f"Currency: {currency}",
            f"Number of portions: {portions}",
            "",
            "INGREDIENT BREAKDOWN"
        ]

        for name, value in items:
            report_lines.append(
                f"{name}: {currency} {value:,.2f}"
            )

        report_lines.extend([
            "",
            f"Ingredient total: {currency} {ingredient_total:,.2f}",
            f"Recipe cost: {currency} {recipe_total:,.2f}",
            f"Full recipe cost: {currency} {full_total:,.2f}",
            f"Full cost per portion: {currency} {full_cost_per_portion:,.2f}",
            f"Target food cost: {target_pct}%",
            f"Suggested price (ingredient target): {currency} {suggested_price:,.2f}",
            f"Suggested price (full cost target): {currency} {full_cost_suggested_price:,.2f}",
            "",
            "Note: Estimates exclude any costs not entered."
        ])

        st.download_button(
            "⬇️ Download costing report",
            data="\n".join(report_lines),
            file_name="chefmate_food_cost_report.txt",
            mime="text/plain",
            use_container_width=True
        )

        st.success("Your food cost analysis is complete!")


def page_nutrition():
    st.header("🥗 AI Nutrition Analyzer")
    st.write(
        "Explore estimated nutritional values, macronutrients "
        "and dietary balance for your recipes."
    )

    st.warning(
        "Nutrition values are AI-generated estimates, not "
        "laboratory measurements or medical advice."
    )

    with st.form("nutrition"):
        st.subheader("Recipe information")

        recipe_name = st.text_input(
            "Recipe or dish name",
            placeholder="e.g. Chicken and vegetable fried rice"
        )

        ingredients = st.text_area(
            "Ingredients with quantities",
            placeholder=(
                "200 g cooked rice\n"
                "150 g chicken breast\n"
                "100 g mixed vegetables\n"
                "1 tbsp olive oil\n"
                "1 egg"
            ),
            height=180
        )

        col1, col2 = st.columns(2)

        with col1:
            servings = st.number_input(
                "Number of servings",
                min_value=1,
                max_value=100,
                value=2
            )

        with col2:
            cooking_method = st.selectbox(
                "Cooking method",
                [
                    "Boiled",
                    "Steamed",
                    "Grilled",
                    "Baked",
                    "Stir-fried",
                    "Deep-fried",
                    "Raw / No cooking",
                    "Other"
                ]
            )

        st.subheader("Dietary analysis")

        dietary_goals = st.multiselect(
            "Dietary preferences or goals",
            [
                "Balanced nutrition",
                "High protein",
                "Weight management",
                "Low sodium",
                "Low sugar",
                "High fibre",
                "Vegetarian",
                "Vegan",
                "Gluten-free",
                "Dairy-free"
            ]
        )

        extra = st.text_area(
            "Additional information (optional)",
            placeholder=(
                "e.g. Skinless chicken, reduced salt, "
                "no added sugar..."
            )
        )

        submit = st.form_submit_button(
            "🔍 Analyze nutrition",
            type="primary",
            use_container_width=True
        )

    if submit:
        if not ingredients.strip():
            st.warning("Please enter your recipe ingredients.")
            return

        prompt = f"""
        Act as a professional nutrition analyst and food science expert.

        Analyze the nutritional composition of this recipe.

        Recipe: {recipe_name or 'Unnamed recipe'}

        Ingredients and quantities:
        {ingredients}

        Servings: {servings}
        Cooking method: {cooking_method}

        Dietary preferences:
        {', '.join(dietary_goals) if dietary_goals else 'No specific goals'}

        Additional information:
        {extra or 'None'}

        Provide a detailed nutritional report with these sections:

        1. RECIPE OVERVIEW
        - Brief description of the recipe.
        - Important nutritional characteristics.

        2. TOTAL RECIPE NUTRITION
        Estimate:
        - Total calories (kcal).
        - Protein (g).
        - Carbohydrates (g).
        - Total fat (g).
        - Saturated fat (g), if reasonably estimable.
        - Fibre (g).
        - Total sugars (g).
        - Sodium (mg).

        3. NUTRITION PER SERVING
        Provide the same nutritional estimates for one serving.

        4. MACRONUTRIENT BALANCE
        Explain the contribution of protein, carbohydrates and fats.

        5. MICRONUTRIENTS
        Identify likely sources of vitamins and minerals.
        Do not invent exact micronutrient values.

        6. DIETARY SUITABILITY
        Assess the requested dietary preferences.
        Clearly identify ingredients that may make the recipe unsuitable.

        7. NUTRITION IMPROVEMENTS
        Give practical suggestions to improve nutritional balance
        without unnecessarily changing the dish.

        8. IMPORTANT LIMITATIONS
        Explain assumptions, uncertain ingredient quantities,
        cooking losses and the effect of portion sizes.

        IMPORTANT:
        - Show estimates, not falsely precise measurements.
        - Distinguish total recipe values from per-serving values.
        - Do not invent missing ingredient quantities.
        - Flag ambiguous quantities.
        - Do not diagnose medical conditions or prescribe diets.
        - Do not claim that a recipe is allergen-free without
          checking ingredients and cross-contact risks.
        """

        with st.spinner("Analyzing recipe nutrition..."):
            result = ask_gemini(prompt)

        if result:
            show_ai_result(
                result,
                "nutrition",
                f"Nutrition analysis - {recipe_name or 'Recipe'}"
            )








def page_mealplan():
    st.header("📅 Smart AI Meal Planner")
    st.write(
        "Plan delicious, balanced meals for your household "
        "with personalized recipes and an organized shopping list."
    )

    with st.form("mealplan"):
        st.subheader("Your meal plan preferences")

        col1, col2 = st.columns(2)

        with col1:
            days = st.selectbox(
                "📆 Plan duration",
                [3, 5, 7],
                index=1,
                format_func=lambda x: f"{x} days"
            )

            people = st.number_input(
                "👨‍👩‍👧‍👦 Number of people",
                min_value=1,
                max_value=30,
                value=2
            )

            cuisine = st.selectbox(
                "🌍 Preferred cuisine",
                [
                    "Sri Lankan",
                    "Any cuisine",
                    "Indian",
                    "Italian",
                    "Chinese",
                    "Japanese",
                    "Thai",
                    "Mediterranean",
                    "Western",
                    "Mixed international"
                ]
            )

        with col2:
            budget = st.text_input(
                "💰 Total budget (optional)",
                placeholder="e.g. LKR 15,000"
            )

            calorie_target = st.text_input(
                "🔥 Daily calorie target (optional)",
                placeholder="e.g. 2000 calories per person"
            )

            cooking_time = st.selectbox(
                "⏱️ Preferred cooking time",
                [
                    "No restriction",
                    "Under 30 minutes",
                    "Under 45 minutes",
                    "Under 60 minutes"
                ]
            )

        preference = st.text_area(
            "🥗 Dietary requirements and food preferences",
            placeholder=(
                "e.g. vegetarian, high protein, "
                "less oil, dairy-free, food allergies..."
            )
        )

        meals = st.multiselect(
            "🍽️ Meals to include",
            ["Breakfast", "Lunch", "Dinner", "Snacks"],
            default=["Breakfast", "Lunch", "Dinner"]
        )

        extra = st.text_area(
            "✨ Additional instructions (optional)",
            placeholder=(
                "e.g. affordable family meals, "
                "more vegetables, traditional home cooking..."
            )
        )

        submit = st.form_submit_button(
            "✨ Generate my meal plan",
            type="primary",
            use_container_width=True
        )

    if submit:
       
        # Validate user inputs
        if not meals:
            st.warning("Please select at least one meal.")
            return

        if len(budget.strip()) > 100:
            st.warning("Please keep the budget description under 100 characters.")
            return

        if len(calorie_target.strip()) > 100:
            st.warning("Please keep the calorie target under 100 characters.")
            return

        if len(preference.strip()) > 1000:
            st.warning("Please shorten your dietary requirements.")
            return

        if len(extra.strip()) > 1000:
            st.warning("Please shorten your additional instructions.")
            return


        meal_list = ", ".join(meals)

        meal_prompt = f"""
You are ChefMate AI, a professional chef,
nutrition-aware meal planner and grocery specialist.

Create a COMPLETE {days}-DAY meal plan.

HOUSEHOLD DETAILS:
- Number of people: exactly {people}
- Cuisine: {cuisine}
- Total budget for the entire plan: {budget or "Not specified"}
- Daily calorie target: {calorie_target or "Not specified"}
- Preferred cooking time: {cooking_time}
- Dietary requirements: {preference or "None specified"}
- Additional preferences: {extra or "None specified"}

MEALS TO INCLUDE:
{meal_list}

IMPORTANT REQUIREMENTS:

1. Create exactly {days} days.
2. Include every selected meal exactly once per day.
3. Do not add meals that were not selected.
4. Provide quantities suitable for exactly {people} people.
5. Include different dishes and reasonable variety.
6. Prefer practical, accessible ingredients.
7. Respect dietary restrictions and stated allergies.
8. Consider the total budget across all days, not per day.
9. Keep cooking times within the requested preference where practical.
10. Include balanced food choices with vegetables, protein
    and suitable carbohydrate sources.
11. If a calorie target is supplied, provide approximate
    estimates rather than claiming medical accuracy.
12. Do not invent exact nutritional or grocery prices.
13. Avoid unnecessary expensive ingredients.

FOR EACH DAY, USE THIS FORMAT:

# DAY 1 - [Theme or description]

For each selected meal:

## Breakfast / Lunch / Dinner / Snacks

**Dish:** Name of the dish.

**Description:** Brief explanation.

**Ingredients for {people} people:**
- Ingredient with quantity and unit.

**Preparation:**
1. Clear cooking instruction.
2. Clear cooking instruction.
3. Continue until complete.

**Estimated preparation and cooking time:** 

**Chef's tip:** A useful practical suggestion.

At the end of each day, provide an approximate
daily calorie estimate if sufficient information is available.

Repeat this structure for every day up to Day {days}.

FINAL REQUIREMENTS:
- Make the plan easy to follow.
- Use clear headings and attractive Markdown.
- Do not create a shopping list in this response.
- Do not omit any selected meal.
- Do not create extra days.
"""

        with st.spinner(
            "👨‍🍳 ChefMate is preparing your personalized meal plan..."
        ):
            complete_plan = ask_gemini(meal_prompt)

        if not complete_plan:
            st.error(
                "The meal plan could not be generated. "
                "Please check your Gemini API connection and try again."
            )
            return

        st.success("Your personalized meal plan is ready!")

        st.subheader("🍽️ Your Complete Meal Plan")
        st.markdown(complete_plan)

        st.divider()
        st.subheader("🛒 Your Consolidated Shopping List")

        shopping_prompt = f"""
You are ChefMate AI, an expert grocery planner.

Create a consolidated shopping list for the following
complete meal plan.

HOUSEHOLD:
- People: {people}
- Duration: {days} days
- Budget: {budget or "Not specified"}
- Cuisine: {cuisine}

MEAL PLAN:
{complete_plan}

SHOPPING LIST REQUIREMENTS:

1. Include ingredients from all days and selected meals.
2. Combine duplicate ingredients.
3. Add quantities together where units are compatible.
4. Keep different units separate when conversion is uncertain.
5. Organize ingredients into categories:

   - Vegetables and fruits
   - Meat, fish and seafood
   - Dairy and eggs
   - Rice, grains and flour
   - Spices and seasonings
   - Oils and sauces
   - Other groceries

6. Do not add ingredients that are not required by the plan.
7. Do not omit ingredients.
8. Identify quantities that need checking.
9. Estimate total cost only when reliable price information
   is available.
10. Never invent grocery prices.

Use checkboxes for each shopping item.

Create a clear and practical shopping list.
"""

        with st.spinner(
            "🛒 Organizing ingredients into your shopping list..."
        ):
            shopping_result = ask_gemini(shopping_prompt)

        if shopping_result:
            st.markdown(shopping_result)

            complete_plan += (
                "\n\n---\n\n"
                "# CONSOLIDATED SHOPPING LIST\n\n"
                + shopping_result
            )
        else:
            st.warning(
                "Your meal plan is ready, but the shopping list "
                "could not be generated. You can still save your meal plan."
            )

        st.divider()

        st.caption(
            "ChefMate AI provides estimated nutritional information "
            "and meal suggestions. Check ingredient quantities, "
            "allergens, food safety and local prices before cooking "
            "or shopping."
        )

        show_ai_result(
            complete_plan,
            "meal_plan",
            f"{days}-day meal plan"
        )

def page_inventory():
    st.header("🥬 Smart Pantry Manager")
    st.write(
        "Manage your kitchen inventory, track expiry dates, "
        "reduce food waste and discover recipes using ingredients "
        "you already have."
    )

    today = date.today()

    # --------------------------------------------------
    # 1. ADD INGREDIENTS
    # --------------------------------------------------
    with st.expander("➕ Add a new ingredient", expanded=True):
        with st.form("pantry_add"):
            ingredient = st.text_input(
                "Ingredient name",
                placeholder="e.g. Rice, chicken, tomatoes"
            )

            quantity = st.text_input(
                "Quantity",
                placeholder="e.g. 500 g, 2 cups, 3 pieces"
            )

            expiry = st.date_input(
                "Expiry date",
                value=today
            )

            submit = st.form_submit_button(
                "➕ Add to my pantry",
                type="primary",
                use_container_width=True
            )

        if submit:
            if not ingredient.strip():
                st.warning("Please enter an ingredient name.")

            else:
                try:
                    conn.execute(
                        """
                        INSERT INTO pantry (ingredient, quantity, expiry)
                        VALUES (?, ?, ?)
                        """,
                        (
                            ingredient.strip(),
                            quantity.strip(),
                            str(expiry)
                        )
                    )

                    conn.commit()
                    st.success(
                        f"{ingredient.strip()} added to your pantry!"
                    )
                    st.rerun()

                except sqlite3.Error:
                    conn.rollback()
                    st.error(
                        "Unable to add this ingredient. Please try again."
                    )

    # --------------------------------------------------
    # 2. LOAD PANTRY DATA
    # --------------------------------------------------
    try:
        rows = conn.execute(
            """
            SELECT id, ingredient, quantity, expiry
            FROM pantry
            ORDER BY expiry ASC, ingredient ASC
            """
        ).fetchall()

    except sqlite3.Error:
        st.error("Unable to load your pantry. Please try again.")
        return

    if not rows:
        st.info(
            "Your pantry is empty. Add your first ingredient above."
        )
        return

    # --------------------------------------------------
    # 3. CLASSIFY INGREDIENTS
    # --------------------------------------------------
    expired = []
    expiring = []
    fresh = []
    unknown_dates = []

    for row in rows:
        try:
            expiry_date = date.fromisoformat(str(row[3]))

            if expiry_date < today:
                expired.append(row)

            elif (expiry_date - today).days <= 7:
                expiring.append(row)

            else:
                fresh.append(row)

        except (ValueError, TypeError):
            unknown_dates.append(row)

    # --------------------------------------------------
    # 4. PANTRY DASHBOARD
    # --------------------------------------------------
    st.divider()
    st.subheader("📊 Pantry overview")

    col1, col2, col3, col4 = st.columns(4)

    col1.metric("Total ingredients", len(rows))
    col2.metric("Expiring soon", len(expiring))
    col3.metric("Fresh", len(fresh))
    col4.metric("Past expiry", len(expired))

    if expired:
        st.error(
            f"⚠️ {len(expired)} ingredient(s) are past their "
            "recorded expiry date. Check food condition and "
            "food-safety guidance before deciding whether to discard."
        )

    if expiring:
        st.warning(
            f"⏰ {len(expiring)} ingredient(s) have a recorded "
            "expiry date within the next 7 days."
        )

    if unknown_dates:
        st.info(
            f"ℹ️ {len(unknown_dates)} ingredient(s) have an "
            "unavailable or invalid expiry date."
        )

    # --------------------------------------------------
    # 5. EXPIRY PRIORITY
    # --------------------------------------------------
    if expiring:
        st.subheader("⏰ Use these ingredients soon")

        for row in expiring:
            try:
                expiry_date = date.fromisoformat(str(row[3]))
                days_left = (expiry_date - today).days

                if days_left == 0:
                    timing = "Expires today"
                else:
                    timing = f"{days_left} day(s) remaining"

                st.write(
                    f"- **{row[1]}** — {row[2] or 'Quantity unknown'} "
                    f"({timing})"
                )

            except (ValueError, TypeError):
                continue

    # --------------------------------------------------
    # 6. SEARCH AND FILTER
    # --------------------------------------------------
    st.divider()
    st.subheader("📦 Your kitchen inventory")

    col1, col2 = st.columns(2)

    with col1:
        search = st.text_input(
            "🔍 Search ingredients",
            placeholder="e.g. rice, chicken, milk"
        ).strip().casefold()

    with col2:
        status_filter = st.selectbox(
            "Filter by expiry status",
            [
                "All ingredients",
                "Expired",
                "Expiring within 7 days",
                "Fresh",
                "Date unavailable"
            ]
        )

    filtered_rows = []

    for row in rows:
        name = str(row[1] or "")
        
        try:
            expiry_date = date.fromisoformat(str(row[3]))

            if expiry_date < today:
                status = "Expired"
            elif (expiry_date - today).days <= 7:
                status = "Expiring within 7 days"
            else:
                status = "Fresh"

        except (ValueError, TypeError):
            status = "Date unavailable"

        matches_search = search in name.casefold()

        matches_status = (
            status_filter == "All ingredients"
            or status_filter == status
        )

        if matches_search and matches_status:
            filtered_rows.append(row)

    st.caption(
        f"Showing {len(filtered_rows)} of {len(rows)} ingredients"
    )

    if not filtered_rows:
        st.info("No matching ingredients found.")

    # --------------------------------------------------
    # 7. INGREDIENT MANAGEMENT
    # --------------------------------------------------
    for rid, name, qty, exp in filtered_rows:

        try:
            expiry_date = date.fromisoformat(str(exp))

            if expiry_date < today:
                status = "🔴 Past expiry"

            elif (expiry_date - today).days <= 7:
                status = "🟠 Expiring soon"

            else:
                status = "🟢 Fresh"

        except (ValueError, TypeError):
            status = "⚪ Date unavailable"

        with st.expander(f"{name} · {status}"):

            st.write(
                f"**Current quantity:** {qty or 'Not specified'}"
            )

            st.write(
                f"**Expiry date:** {exp or 'Not specified'}"
            )

            with st.form(f"pantry_edit_{rid}"):

                new_quantity = st.text_input(
                    "Update quantity",
                    value=qty or ""
                )

                try:
                    current_expiry = date.fromisoformat(str(exp))
                except (ValueError, TypeError):
                    current_expiry = today

                new_expiry = st.date_input(
                    "Update expiry date",
                    value=current_expiry,
                    key=f"pantry_expiry_{rid}"
                )

                update = st.form_submit_button(
                    "💾 Save changes",
                    use_container_width=True
                )

            if update:
                try:
                    conn.execute(
                        """
                        UPDATE pantry
                        SET quantity = ?, expiry = ?
                        WHERE id = ?
                        """,
                        (
                            new_quantity.strip(),
                            str(new_expiry),
                            rid
                        )
                    )

                    conn.commit()
                    st.success("Ingredient updated successfully!")
                    st.rerun()

                except sqlite3.Error:
                    conn.rollback()
                    st.error("Unable to update this ingredient.")

            if st.button(
                "🗑️ Remove ingredient",
                key=f"pantry_delete_{rid}",
                use_container_width=True
            ):
                try:
                    conn.execute(
                        "DELETE FROM pantry WHERE id = ?",
                        (rid,)
                    )

                    conn.commit()
                    st.success("Ingredient removed from your pantry.")
                    st.rerun()

                except sqlite3.Error:
                    conn.rollback()
                    st.error("Unable to remove this ingredient.")

    # --------------------------------------------------
    # 8. AI RECIPE SUGGESTIONS
    # --------------------------------------------------
    st.divider()
    st.subheader("👩‍🍳 Create recipes from your pantry")

    st.write(
        "ChefMate can suggest recipes using your available ingredients "
        "and prioritise ingredients approaching their recorded expiry dates."
    )

    if st.button(
        "✨ Suggest recipes using my ingredients",
        type="primary",
        use_container_width=True
    ):

        # Exclude ingredients past their recorded expiry date.
        usable_rows = fresh + expiring + unknown_dates

        if not usable_rows:
            st.warning(
                "No ingredients are currently available for recipe "
                "suggestions. Check your pantry and expiry dates."
            )
            return

        pantry_text = "\n".join(
            (
                f"- {r[1]}: {r[2] or 'Quantity unknown'} "
                f"(Recorded expiry: {r[3] or 'Unknown'})"
            )
            for r in usable_rows
        )

        prompt = f"""
You are ChefMate AI, an expert professional chef and food-waste
reduction assistant.

Suggest 3 practical and delicious recipes using these pantry ingredients.

AVAILABLE PANTRY INGREDIENTS:
{pantry_text}

IMPORTANT REQUIREMENTS:

1. Prioritise ingredients approaching their recorded expiry dates.
2. Never recommend using ingredients that are past their recorded
   expiry date.
3. An unknown expiry date does not prove that food is safe.
   Remind the user to inspect it before use.
4. Respect the quantities available. Do not assume unlimited stock.
5. Identify ingredients that need to be purchased separately.
6. Suggest practical ways to use leftover ingredients.
7. Include ingredient quantities and serving sizes.
8. Provide clear, numbered cooking instructions.
9. Include preparation time and cooking time.
10. Suggest safe storage practices where appropriate.
11. Do not claim that food is safe based only on its appearance
    or recorded expiry date.

For each recipe include:

- Recipe name
- Short description
- Ingredients and quantities
- Pantry ingredients used
- Additional ingredients to purchase
- Preparation instructions
- Cooking time
- Suggested servings
- Food-waste reduction tip

Finish with a short section explaining which pantry ingredients
should be considered first to reduce waste.

Use clear, attractive Markdown formatting.
"""

        with st.spinner("👩‍🍳 ChefMate is creating pantry recipes..."):
            try:
                result = ask_gemini(prompt)

                if result:
                    show_ai_result(
                        result,
                        "pantry_recipes",
                        "Smart pantry recipe suggestions"
                    )

            except Exception:
                st.error(
                    "Unable to generate pantry recipes. "
                    "Please try again."
                )




def page_shopping():
    st.header("🛒 AI Shopping List Generator")
    st.write(
        "Create a practical shopping list from your recipes or meal plan. "
        "ChefMate combines ingredients, estimates quantities and helps "
        "reduce unnecessary purchases."
    )

    with st.form("shopping_form"):
        st.subheader("1. Your meals")

        recipes = st.text_area(
            "Enter your recipes or menu items",
            placeholder=(
                "Chicken curry\n"
                "Rice\n"
                "Dhal curry\n"
                "Vegetable salad\n"
                "Fish ambul thiyal"
            ),
            height=160
        )

        col1, col2 = st.columns(2)

        with col1:
            people = st.number_input(
                "Number of people",
                min_value=1,
                max_value=100,
                value=4,
                step=1
            )

        with col2:
            days = st.number_input(
                "Number of days",
                min_value=1,
                max_value=30,
                value=3,
                step=1
            )

        st.subheader("2. Shopping preferences")

        col3, col4 = st.columns(2)

        with col3:
            budget = st.selectbox(
                "Budget",
                ["Economical", "Moderate", "Flexible", "No specific budget"]
            )

        with col4:
            cuisine = st.selectbox(
                "Cuisine preference",
                [
                    "Sri Lankan",
                    "Indian",
                    "Western",
                    "Asian",
                    "Mixed cuisine",
                    "No preference"
                ]
            )

        dietary = st.text_input(
            "Dietary requirements or allergies",
            placeholder="e.g. Vegetarian, lactose-free, peanut allergy"
        )

        available = st.text_area(
            "Ingredients already available",
            placeholder=(
                "Enter ingredients and quantities if known.\n"
                "e.g. Rice 2 kg, salt 500 g, onions 3"
            )
        )

        extra = st.text_area(
            "Additional instructions (optional)",
            placeholder=(
                "e.g. Include household essentials, "
                "avoid expensive ingredients"
            )
        )

        submit = st.form_submit_button(
            "✨ Generate My Shopping List",
            type="primary",
            use_container_width=True
        )

    if not submit:
        return

    if not recipes.strip():
        st.warning("Please enter at least one recipe or menu item.")
        return

    prompt = f"""
You are ChefMate AI, an expert grocery planner and professional chef.

Create a detailed, realistic and consolidated shopping list.

MEALS AND RECIPES:
{recipes}

NUMBER OF PEOPLE: {people}
NUMBER OF DAYS: {days}
BUDGET: {budget}
CUISINE: {cuisine}
DIETARY REQUIREMENTS AND ALLERGIES: {dietary or "Not specified"}
EXISTING KITCHEN STOCK: {available or "Not specified"}
ADDITIONAL INSTRUCTIONS: {extra or "None"}

QUANTITY AND PLANNING RULES:

1. Plan quantities for exactly {people} people over {days} days.
2. Treat the entered meals as the meals to be covered during this period.
3. If meal frequency or serving sizes are unclear, state your assumptions.
4. Combine duplicate ingredients across all recipes.
5. Use one consolidated quantity for each ingredient.
6. Distinguish between required quantities and quantities already available.
7. Subtract existing stock only when its quantity is known.
8. Never assume that an ingredient is available in unlimited quantities.
9. If existing stock has no quantity, list it under "Check Existing Stock"
   instead of subtracting an invented amount.
10. Use sensible units: kg, g, litres, ml, packets, pieces or bunches.
11. Round quantities to practical shopping amounts.
12. Clearly label estimates and assumptions.
13. Do not invent exact supermarket prices.
14. Respect dietary requirements and allergies throughout the list.
15. For allergies, identify possible ingredient and cross-contamination
    concerns. Do not claim a product is allergy-safe without label checks.
16. Prioritise affordable, commonly available ingredients where appropriate.
17. Avoid unnecessary purchases and excessive quantities.

ORGANISE THE SHOPPING LIST INTO:

- Vegetables and fruits
- Meat, fish and seafood
- Dairy and eggs
- Grains, rice and flour
- Spices and seasonings
- Pantry and cooking essentials
- Other items

OUTPUT FORMAT:

# CHEFMATE SHOPPING LIST

## 1. Meal Plan Summary
Include people, days, meals and planning assumptions.

## 2. Consolidated Shopping List
Use a table with:
- Ingredient
- Total quantity to buy
- Recipe or recipes using it
- Approximate or calculated quantity

Group items under the shopping categories above.

## 3. Existing Kitchen Stock
List ingredients already available and their quantities.
Do not count these as purchases when their quantities are unknown.

## 4. Items to Check at Home
List ingredients whose availability or quantity needs checking.

## 5. Budget-Saving Suggestions
Suggest practical ways to reduce waste and cost.

## 6. Final Shopping Checklist
Use Markdown checkboxes for every item that needs purchasing.

## 7. Important Notes
Explain assumptions, estimates, allergy precautions and quantities
that may need adjustment.

Make the result clear, organised and convenient to use while shopping.
"""

    with st.spinner("🛒 ChefMate is preparing your shopping list..."):
        try:
            result = ask_gemini(prompt)

            if result:
                st.success("Your shopping list is ready!")

                show_ai_result(
                    result,
                    "shopping_list",
                    "Shopping list"
                )

                st.download_button(
                    "⬇️ Download Shopping List",
                    data=result,
                    file_name="chefmate_shopping_list.txt",
                    mime="text/plain",
                    use_container_width=True,
                    key="download_shopping_list"
                )

        except Exception:
            st.error(
                "ChefMate could not generate your shopping list. "
                "Please check your connection and try again."
            )



def page_reviews():
    st.header("💬 Customer Review Analyzer")
    st.write(
        "Understand customer feedback, discover recurring issues, "
        "and find practical ways to improve your food business."
    )

    with st.form("reviews_form"):
        st.subheader("Customer feedback")

        reviews = st.text_area(
            "Paste customer reviews",
            placeholder=(
                "Example:\n"
                "The food was delicious and fresh.\n"
                "The delivery took too long.\n"
                "The staff were friendly and helpful."
            ),
            height=220
        )

        col1, col2 = st.columns(2)

        with col1:
            business_name = st.text_input(
                "Business name (optional)",
                placeholder="e.g. Green Garden Cafe"
            )

            business_type = st.selectbox(
                "Business type",
                [
                    "Restaurant",
                    "Cafe",
                    "Bakery",
                    "Hotel",
                    "Food delivery service",
                    "Catering business",
                    "Other"
                ]
            )

        with col2:
            focus = st.selectbox(
                "Analysis focus",
                [
                    "Complete business analysis",
                    "Food quality and taste",
                    "Customer service",
                    "Pricing and value",
                    "Delivery and packaging",
                    "Cleanliness and atmosphere"
                ]
            )

            audience = st.text_input(
                "Target customers (optional)",
                placeholder="e.g. Families, students, tourists"
            )

        extra = st.text_area(
            "Additional instructions (optional)",
            placeholder="What would you particularly like to understand?"
        )

        submitted = st.form_submit_button(
            "✨ Analyse Customer Feedback",
            type="primary",
            use_container_width=True
        )

    if submitted:
        if not reviews.strip():
            st.warning("Please enter at least one customer review.")
            return

        prompt = f"""
        You are ChefMate AI, an expert customer experience analyst
        specializing in restaurants and food businesses.

        Analyse the customer feedback provided below.

        BUSINESS NAME: {business_name or "Not provided"}
        BUSINESS TYPE: {business_type}
        TARGET CUSTOMERS: {audience or "Not specified"}
        ANALYSIS FOCUS: {focus}
        ADDITIONAL INSTRUCTIONS: {extra or "None"}

        CUSTOMER REVIEWS:
        {reviews}

        Prepare a professional report with these sections:

        1. EXECUTIVE SUMMARY
        Give a concise overview of the feedback and the main findings.

        2. CUSTOMER SENTIMENT
        Identify positive, negative, neutral and mixed feedback.
        Explain the overall sentiment.
        Only provide counts or percentages if you can reliably
        determine the number of individual reviews.
        Never invent statistics.

        3. WHAT CUSTOMERS LOVE
        Identify recurring positive themes, strengths and praised
        experiences. Support findings with examples from the reviews.

        4. MAIN CUSTOMER COMPLAINTS
        Identify repeated problems, concerns and areas of
        dissatisfaction. Explain their possible business impact.

        5. BUSINESS PERFORMANCE INSIGHTS
        Analyse relevant areas such as:
        - Food quality and taste
        - Staff behaviour and service
        - Cleanliness and atmosphere
        - Pricing and value
        - Delivery and packaging

        Only discuss areas supported by the supplied feedback.

        6. IMPROVEMENT RECOMMENDATIONS
        Give specific, realistic and practical recommendations.

        7. PRIORITIZED ACTION PLAN
        Organize improvements into:
        - Immediate actions
        - Short-term actions
        - Long-term improvements

        Include suggested responsible roles and ways to measure
        whether each improvement is successful.

        8. MANAGEMENT CONCLUSION
        Finish with the most important actions the business
        should take next.

        IMPORTANT:
        - Do not create star ratings or numerical business ratings.
        - Do not invent customer reviews, quotations or statistics.
        - Clearly distinguish evidence from assumptions.
        - Be constructive, honest and professional.
        - Protect customer privacy.
        - Use clear headings, tables where useful, and Markdown.
        """

        try:
            with st.spinner(
                "🔍 ChefMate is analysing customer feedback..."
            ):
                result = ask_gemini(prompt)

            if result:
                st.success("Your customer feedback analysis is ready!")

                show_ai_result(
                    result,
                    "review_analysis",
                    "Customer feedback analysis"
                )

                st.download_button(
                    "📥 Download Analysis Report",
                    data=result,
                    file_name="chefmate_customer_review_analysis.txt",
                    mime="text/plain",
                    use_container_width=True
                )

        except Exception as e:
            st.error(
                f"Unable to analyse the reviews. Please try again. Details: {e}"
            )


def page_cuisine():
    st.header("🌍 International Cuisine Expert")
    st.write(
        "Explore the world's culinary traditions, discover authentic "
        "dishes and learn professional cooking techniques."
    )

    with st.form("cuisine_explorer_form"):
        st.subheader("Discover a world of flavours")

        country = st.text_input(
            "🌎 Country or cuisine",
            placeholder="e.g. Sri Lanka, Japan, Mexico, Italian"
        )

        col1, col2 = st.columns(2)

        with col1:
            topic = st.selectbox(
                "What would you like to explore?",
                [
                    "Complete cuisine guide",
                    "Famous traditional dishes",
                    "Traditional ingredients and spices",
                    "Cooking techniques",
                    "Food culture and traditions",
                    "Regional specialities",
                    "Street food",
                    "Traditional desserts"
                ]
            )

            experience = st.selectbox(
                "Your cooking experience",
                [
                    "Beginner",
                    "Intermediate",
                    "Advanced",
                    "Professional chef"
                ]
            )

        with col2:
            recipe_interest = st.selectbox(
                "Recipe preference",
                [
                    "No recipe needed",
                    "Traditional authentic recipe",
                    "Easy beginner-friendly recipe",
                    "Modern interpretation",
                    "Vegetarian recipe",
                    "Vegan recipe"
                ]
            )

            difficulty = st.selectbox(
                "Preferred cooking difficulty",
                ["Any", "Easy", "Medium", "Advanced"]
            )

        ingredients = st.text_area(
            "Available ingredients (optional)",
            placeholder="e.g. rice, coconut milk, chicken, cinnamon..."
        )

        dietary = st.text_input(
            "Dietary requirements or allergies (optional)",
            placeholder="e.g. vegetarian, dairy-free, peanut allergy"
        )

        extra = st.text_area(
            "Additional questions or preferences (optional)",
            placeholder="e.g. Explain the traditional spices and serving style."
        )

        submitted = st.form_submit_button(
            "✨ Explore This Cuisine",
            type="primary",
            use_container_width=True
        )

    if submitted:
        if not country.strip():
            st.warning("Please enter a country or cuisine.")
            return

        prompt = f"""
        You are ChefMate AI, an expert international chef,
        culinary researcher and food culture educator.

        Create a detailed, engaging and educational exploration
        of the requested cuisine.

        COUNTRY OR CUISINE: {country}
        EXPLORATION TOPIC: {topic}
        USER EXPERIENCE: {experience}
        RECIPE PREFERENCE: {recipe_interest}
        COOKING DIFFICULTY: {difficulty}
        AVAILABLE INGREDIENTS: {ingredients or "Not specified"}
        DIETARY REQUIREMENTS AND ALLERGIES: {dietary or "Not specified"}
        ADDITIONAL REQUESTS: {extra or "None"}

        ORGANIZE YOUR RESPONSE USING RELEVANT SECTIONS:

        1. INTRODUCTION
        Introduce the cuisine and its culinary identity.

        2. FOOD HISTORY AND CULTURE
        Explain important historical influences, food traditions
        and cultural significance.

        3. FAMOUS AND TRADITIONAL DISHES
        Describe notable dishes, their main ingredients,
        flavours and regional differences.

        4. INGREDIENTS AND SPICES
        Explain important ingredients, spices, herbs and
        their contribution to flavour.

        5. COOKING TECHNIQUES
        Describe traditional cooking methods and useful
        techniques with beginner-friendly explanations.

        6. AUTHENTIC RECIPE
        If the selected recipe preference requests a recipe,
        provide one suitable traditional or clearly labelled
        adapted recipe.

        Include:
        - Recipe name
        - Cultural or regional background
        - Preparation and cooking time
        - Servings
        - Exact ingredient quantities
        - Numbered cooking instructions
        - Important chef tips
        - Serving suggestions

        7. INGREDIENT SUBSTITUTIONS
        Suggest practical alternatives when traditional
        ingredients are difficult to find.
        Explain how substitutions may change the flavour.

        8. FOOD PRESENTATION
        Explain traditional serving styles and presentation ideas.

        9. CULINARY DISCOVERY
        Suggest other dishes or culinary traditions worth exploring.

        IMPORTANT GUIDELINES:
        - Respect the culture and traditions of the cuisine.
        - Recognize regional and family variations.
        - Do not claim that one recipe represents an entire country.
        - Do not invent historical facts or cultural traditions.
        - Distinguish traditional recipes from modern adaptations.
        - Respect dietary restrictions and allergy warnings.
        - Explain unfamiliar ingredients clearly.
        - Make instructions practical and easy to follow.

        Use attractive headings, tables where useful and
        well-organized Markdown.
        """

        try:
            with st.spinner(
                f"🌍 ChefMate is exploring the flavours of {country}..."
            ):
                result = ask_gemini(prompt)

            if result:
                st.success("Your culinary exploration is ready!")

                show_ai_result(
                    result,
                    "cuisine",
                    f"{country} - {topic}"
                )

                st.download_button(
                    "📥 Download Cuisine Guide",
                    data=result,
                    file_name="chefmate_international_cuisine_guide.txt",
                    mime="text/plain",
                    use_container_width=True
                )

        except Exception as e:
            st.error(
                f"Unable to explore this cuisine. Please try again. "
                f"Details: {e}"
            )

def page_saved():
    st.header("📚 Saved ChefMate Results")
    st.write(
        "Your personal collection of recipes, meal plans "
        "and cooking ideas."
    )

    # Safely retrieve saved results
    try:
        rows = conn.execute(
            """
            SELECT id, item_type, title, content, created_at
            FROM saved_items
            ORDER BY id DESC
            """
        ).fetchall()

    except sqlite3.Error:
        st.error("Unable to load saved results. Please try again.")
        return

    if not rows:
        st.info(
            "No saved results yet. Generate something "
            "and use its Save button."
        )
        return

    # Dashboard statistics
    total = len(rows)
    categories = sorted({
        str(row[1] or "Other") for row in rows
    })

    col1, col2 = st.columns(2)
    col1.metric("Total Saved Results", total)
    col2.metric("Categories", len(categories))

    st.divider()

    # Search
    search = st.text_input(
        "🔍 Search your saved results",
        placeholder="Search recipes, meal plans, ingredients..."
    ).strip().casefold()

    # Category filter
    selected_category = st.selectbox(
        "Filter by category",
        ["All Categories"] + categories
    )

    # Filter results
    filtered_rows = []

    for rid, kind, title, content, created in rows:
        kind = str(kind or "Other")
        title = str(title or "Untitled result")
        content = str(content or "")
        created = str(created or "Date unavailable")

        matches_search = (
            search in title.casefold()
            or search in content.casefold()
        )

        matches_category = (
            selected_category == "All Categories"
            or selected_category == kind
        )

        if matches_search and matches_category:
            filtered_rows.append(
                (rid, kind, title, content, created)
            )

    st.caption(
        f"Showing {len(filtered_rows)} of {total} saved results"
    )

    if not filtered_rows:
        st.warning("No matching saved results found.")
        return

    # Display results
    for rid, kind, title, content, created in filtered_rows:

        with st.expander(
            f"📄 {title} · {kind} · {created}"
        ):
            st.markdown(content)
            st.divider()

            col1, col2 = st.columns(2)

            with col1:
                st.download_button(
                    "⬇️ Download",
                    data=f"{title}\n\n{content}",
                    file_name=f"chefmate_{rid}.txt",
                    mime="text/plain",
                    key=f"saved_download_{rid}",
                    use_container_width=True
                )

            with col2:
                if st.button(
                    "🗑️ Delete",
                    key=f"saved_del_{rid}",
                    use_container_width=True
                ):
                    try:
                        conn.execute(
                            "DELETE FROM saved_items WHERE id = ?",
                            (rid,)
                        )
                        conn.commit()

                        st.success("Saved result deleted.")
                        st.rerun()

                    except sqlite3.Error:
                        conn.rollback()
                        st.error(
                            "Unable to delete this result. "
                            "Please try again."
                        )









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

def generate_food_image(prompt):
    client = ai_client()

    if client is None:
        st.error("Gemini API key is not configured. Check Streamlit Secrets.")
        return None

    try:
        response = client.models.generate_content(
            model="gemini-3.1-flash-lite-image",
            contents=prompt,
            config=types.GenerateContentConfig(
                response_modalities=["IMAGE"],
                image_config=types.ImageConfig(
                    aspect_ratio="4:3"
                )
            )
        )

        for part in response.parts or []:
            if part.inline_data:
                return part.as_image()

        st.warning("No image was returned. You can still use the written plating design.")
        return None

    except Exception as exc:
        st.warning("Image generation is temporarily unavailable. Your written design can still be used.")
        st.caption(f"Technical details: {exc}")
        return None

# DISPLAY SELECTED PAGE
st.divider()

PAGES[selected]()

# FOOTER
st.markdown("""
<div class="small-footer">
    © 2026 ChefMate AI · Cook smarter. Live better. 🍃
</div>
""", unsafe_allow_html=True)

