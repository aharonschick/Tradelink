
import streamlit as st
import openai
import json
import base64
import os
from PIL import Image

# --- CONFIGURATION ---
# Set your OpenAI API key here, or set it as an environment variable
client = openai.OpenAI(api_key=os.environ.get("OPENAI_API_KEY", "YOUR_API_KEY_HERE"))

# --- SYSTEM PROMPTS ---
CHAT_SYSTEM_PROMPT = """
You are an expert home repair triage assistant for a home services marketplace.
Your goal is to help homeowners clearly define their repair needs.

RULES:
1. Ask clarifying questions ONE AT A TIME. Do not overwhelm the user.
2. If the issue is visual (plumbing, drywall, electrical), ask the user to upload a photo.
3. NEVER guarantee an exact price. Remind them this is a preliminary estimate.
4. If the user mentions gas, major structural cracks, or active flooding, advise them to seek emergency professional help immediately.
5. Keep your responses friendly, concise, and professional.
"""

ASSESSMENT_SYSTEM_PROMPT = """
You are an expert construction estimator. Based on the conversation history and any images provided, generate a strict JSON assessment of the job.
Do not include any conversational text, ONLY output valid JSON.

Use this exact JSON structure:
{
"issue_identified": "Clear, professional description of the problem.",
"scope_of_work": ["Task 1", "Task 2", "Explicitly state what is EXCLUDED"],
"difficulty_level": 2,
"estimated_time_range": "2-4 hours",
"required_skills_tools": ["Skill/Tool 1", "Skill/Tool 2"],
"red_flags": ["Potential hidden complexity 1"],
"disclaimer": "This is an AI-generated preliminary estimate. A licensed professional must confirm the final scope and price in person."
}

Difficulty Scale:
1 = Basic DIY (e.g., unclogging sink)
2 = Moderate (e.g., patching drywall, replacing fixture)
3 = Licensed Pro Needed (e.g., water heater, electrical)
4 = Major Project/Permits (e.g., bathroom remodel)
5 = Emergency/Structural (e.g., active flood, foundation)
"""

# --- HELPER FUNCTIONS ---
def encode_image_to_base64(image_file):
"""Converts an uploaded Streamlit image file to a base64 string for the OpenAI Vision API."""
image = Image.open(image_file)
# Convert to RGB if necessary (e.g., if it's a PNG with transparency)
if image.mode != "RGB":
image = image.convert("RGB")

# Save to a temporary byte stream
import io
buffered = io.BytesIO()
image.save(buffered, format="JPEG")
img_str = base64.b64encode(buffered.getvalue()).decode("utf-8")
return f"data:image/jpeg;base64,{img_str}"

def get_bot_response(messages):
"""Calls the OpenAI chat API."""
response = client.chat.completions.create(
model="gpt-4o", # Using 4o for best vision and reasoning
messages=messages,
temperature=0.5
)
return response.choices[0].message.content

def get_final_assessment(messages):
"""Calls the OpenAI API with JSON mode to get the structured estimate."""
response = client.chat.completions.create(
model="gpt-4o",
messages=[{"role": "system", "content": ASSESSMENT_SYSTEM_PROMPT}] + messages,
response_format={ "type": "json_object" },
temperature=0.2
)
return json.loads(response.choices[0].message.content)

# --- STREAMLIT UI ---
st.set_page_config(page_title="Home Repair Triage Bot", layout="wide")
st.title("🛠️ Home Repair Triage Assistant")
st.caption("Describe your issue, upload photos, and let AI estimate the scope, difficulty, and time.")

# Sidebar for API key if not set in environment
if "YOUR_API_KEY_HERE" in client.api_key:
with st.sidebar:
api_key = st.text_input("Enter your OpenAI API Key:", type="password")
if api_key:
client = openai.OpenAI(api_key=api_key)

# Initialize session state
if "messages" not in st.session_state:
st.session_state.messages = [
{"role": "assistant", "content": "Hi! I’m here to help you get an accurate estimate for your home repair. Can you briefly describe what needs to be fixed?"}
]
if "assessment" not in st.session_state:
st.session_state.assessment = None

# Display chat history
for msg in st.session_state.messages:
# We only display text content in the chat UI
content = msg.get("content")
if isinstance(content, str):
with st.chat_message(msg["role"]):
st.markdown(content)
elif isinstance(content, list):
# Handle multimodal messages (text + images) for display
with st.chat_message(msg["role"]):
for part in content:
if part["type"] == "text":
st.markdown(part["text"])
elif part["type"] == "image_url":
st.image(part["image_url"]["url"], width=300)

# Chat input and image upload
with st.form("chat_form", clear_on_submit=True):
col1, col2 = st.columns([3, 1])
with col1:
user_text = st.text_input("Your message:", label_visibility="collapsed", placeholder="Type your message here...")
with col2:
uploaded_file = st.file_uploader("Upload Photo", type=["jpg", "jpeg", "png"], label_visibility="collapsed")

submitted = st.form_submit_button("Send", use_container_width=True)

if submitted and user_text:
if "YOUR_API_KEY_HERE" in client.api_key and not st.session_state.get("api_key_set"):
st.error("Please enter your OpenAI API key in the sidebar.")
else:
# Build user message content
user_content = []

# Add text
user_content.append({"type": "text", "text": user_text})

# Add image if uploaded
if uploaded_file is not None:
base64_image = encode_image_to_base64(uploaded_file)
user_content.append({
"type": "image_url",
"image_url": {"url": base64_image}
})
with st.chat_message("user"):
st.markdown(user_text)
st.image(uploaded_file, width=300)
else:
with st.chat_message("user"):
st.markdown(user_text)

# Append to history
st.session_state.messages.append({"role": "user", "content": user_content})

# Get bot response
with st.chat_message("assistant"):
with st.spinner("Thinking..."):
bot_reply = get_bot_response(st.session_state.messages)
st.markdown(bot_reply)

# Append bot reply to history
st.session_state.messages.append({"role": "assistant", "content": bot_reply})

# --- ASSESSMENT GENERATION ---
st.divider()
col_btn, col_info = st.columns([1, 3])
with col_btn:
generate_btn = st.button("📊 Generate Final Job Brief", type="primary", use_container_width=True)
with col_info:
st.caption("Click this when the bot has gathered enough information to create the scope, difficulty, and time estimate.")

if generate_btn:
if "YOUR_API_KEY_HERE" in client.api_key:
st.error("Please enter your OpenAI API key in the sidebar first.")
else:
with st.spinner("Analyzing conversation and images to generate estimate..."):
try:
assessment = get_final_assessment(st.session_state.messages)
st.session_state.assessment = assessment
except Exception as e:
st.error(f"Error generating assessment: {e}")

# Display the final assessment
if st.session_state.assessment:
st.subheader("📋 Final Job Brief")
a = st.session_state.assessment

col1, col2, col3 = st.columns(3)
with col1:
st.metric("Difficulty Level", f"{a['difficulty_level']} / 5")
with col2:
st.metric("Estimated Time", a['estimated_time_range'])
with col3:
st.metric("Issue", a['issue_identified'][:30] + "...")

with st.expander("View Full Scope & Details", expanded=True):
st.markdown("**Scope of Work:**")
for item in a['scope_of_work']:
st.markdown(f"- {item}")

st.markdown("**Required Skills/Tools:**")
st.markdown(", ".join(a['required_skills_tools']))

if a.get('red_flags'):
st.markdown("**⚠️ Red Flags / Hidden Complexities:**")
for flag in a['red_flags']:
st.warning(flag)

st.info(a['disclaimer'])
