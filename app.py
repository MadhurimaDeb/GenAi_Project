from dotenv import load_dotenv
load_dotenv()

import os
import io
import streamlit as st
import google.generativeai as genai
from PIL import Image

# Optional PDF → image conversion
try:
    from pdf2image import convert_from_bytes
    PDF2IMAGE_AVAILABLE = True
except Exception:
    PDF2IMAGE_AVAILABLE = False

# ------------------------ STREAMLIT UI SETUP ------------------------ #
st.set_page_config(page_title="Gemini Vision – Invoice Extractor", layout="centered")
st.header("📄 Gemini Vision – Multi-Language Invoice Extractor")

# ------------------------ API KEY SETUP ---------------------------- #
API_KEY = os.getenv("GOOGLE_API_KEY")

if not API_KEY:
    st.error("❌ GOOGLE_API_KEY not found in .env file.")
    st.stop()

genai.configure(api_key=API_KEY)

# ------------------------ DEFAULT MODEL ---------------------------- #
DEFAULT_MODEL = "gemini-2.5-flash"

if "model_name" not in st.session_state:
    st.session_state["model_name"] = DEFAULT_MODEL

# ------------------------ LOAD MODEL ------------------------------- #
try:
    model = genai.GenerativeModel(st.session_state["model_name"])
except Exception as e:
    st.error(f"❌ Failed to initialize model: {e}")
    model = None


# =====================================================================
# ❗❗ Helper Functions
# =====================================================================

def pil_to_bytes(img, fmt="PNG"):
    buf = io.BytesIO()
    img.save(buf, format=fmt)
    return buf.getvalue()

def convert_upload_to_image_bytes(uploaded):
    """
    Converts uploaded JPG/PNG/PDF into Gemini-compatible image parts.
    """
    if uploaded is None:
        raise FileNotFoundError("No file uploaded.")

    bytes_data = uploaded.getvalue()

    # PDF → PNG conversion (first page)
    if uploaded.type == "application/pdf":
        if not PDF2IMAGE_AVAILABLE:
            raise RuntimeError("Install pdf2image + poppler to use PDF uploads.")
        pages = convert_from_bytes(bytes_data, first_page=1, last_page=1, dpi=200)
        png_bytes = pil_to_bytes(pages[0])
        return [{"mime_type": "image/png", "data": png_bytes}]

    # Normal image
    if uploaded.type.startswith("image/"):
        return [{"mime_type": uploaded.type, "data": bytes_data}]

    raise RuntimeError(f"Unsupported file type: {uploaded.type}")

def list_available_models():
    try:
        names = []
        for m in genai.list_models():
            names.append(m.name)
        return names
    except Exception as e:
        return [f"Error listing models: {e}"]

def ask_gemini(user_query, image_parts):
    if model is None:
        return "❌ Model not loaded."

    try:
        response = model.generate_content(
            [
                user_query,
                image_parts[0],
                """You are an expert invoice extractor. 
                Only answer questions related to the uploaded invoice."""
            ]
        )
        return response.text
    except Exception as e:
        return f"❌ API call failed: {e}"


# =====================================================================
# UI COMPONENTS
# =====================================================================

st.caption(f"🔧 Using model: **{st.session_state['model_name']}**")

user_input = st.text_input("Ask something about your invoice:")

uploaded_file = st.file_uploader(
    "Upload an image or PDF:",
    type=["png", "jpg", "jpeg", "pdf"]
)

# Show preview
if uploaded_file:
    if uploaded_file.type == "application/pdf":
        if PDF2IMAGE_AVAILABLE:
            pages = convert_from_bytes(uploaded_file.getvalue(), first_page=1, last_page=1, dpi=200)
            st.image(pages[0], caption="PDF – First Page", use_column_width=True)
        else:
            st.error("Install pdf2image & poppler to preview PDFs.")
    else:
        st.image(uploaded_file, caption="Uploaded Image", use_column_width=True)

# ------------------------- Model Switching UI ---------------------- #
st.markdown("---")
st.subheader("🔄 Change Model (Optional)")

available_models = list_available_models()
selected = st.selectbox("Available Models:", available_models)

if st.button("Set Model"):
    st.session_state["model_name"] = selected
    st.success(f"Model changed to: {selected}")
    st.rerun()

st.markdown("---")

# ------------------------- Submit Button --------------------------- #
if st.button("Process Invoice"):
    if not uploaded_file:
        st.warning("Please upload a file first.")
    else:
        try:
            image_parts = convert_upload_to_image_bytes(uploaded_file)
        except Exception as e:
            st.error(f"❌ Error processing image/PDF: {e}")
        else:
            with st.spinner("Analyzing invoice…"):
                result = ask_gemini(user_input or "", image_parts)
            st.subheader("📥 Response")
            st.write(result)
