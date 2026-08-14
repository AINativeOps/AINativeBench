# src/email_auto_responder_flow/app.py
import streamlit as st
import requests
import json
import time

# Set Streamlit page configuration and title
st.set_page_config(page_title="Email Auto Responder", layout="wide")
st.title("📧 Email Auto Responder System")

st.write(
    "Configure and trigger automated email analysis and response generation using CrewAI!"
)

# Create two columns for better layout
col1, col2 = st.columns([1, 1])

with col1:
    st.header("⚙️ Configuration")

    # Email processing settings
    time_filter = st.selectbox(
        "Email Time Range",
        [
            "in:inbox",
            "after:newer_than:1d",
            "after:newer_than:3d",
            "after:newer_than:1w",
        ],
        index=0,
        help="Select the time range for fetching emails (in:inbox = all emails, no time limit)",
    )

    # Email index selection (required)
    email_index = st.number_input(
        "Email Index to Process (Required)",
        min_value=0,
        max_value=100,
        value=0,
        help="Specify email index (0-based, required). All-email mode has been disabled.",
    )

    # User context settings
    user_context = st.text_area(
        "User Context Information",
        value="John Doe, AI Engineer at tech company in San Francisco. Professional communication style preferred.",
        height=100,
        help="Provide context about the user for personalized responses",
    )

    # Response preferences
    response_style = st.selectbox(
        "Response Style",
        ["Professional", "Casual", "Formal", "Friendly"],
        index=0,
        help="Choose the tone for auto-generated responses",
    )

    # Auto-response settings
    auto_create_drafts = st.checkbox(
        "Auto-create drafts",
        value=True,
        help="Automatically create email drafts for approved responses",
    )

with col2:
    st.header("📊 Status")

    # Status placeholders
    status_container = st.container()
    results_container = st.container()

# URL for the Flask backend API
FLASK_API_URL = "http://localhost:5000/process_emails"

# Main processing button
if st.button("🚀 Process Emails", type="primary", use_container_width=True):
    if not user_context:
        st.error("Please provide user context information!")
    else:
        with status_container:
            st.info("🔄 Processing emails...")
            progress_bar = st.progress(0)

        try:
            # Prepare the payload for the Flask API
            payload = {
                "time_filter": time_filter,
                "user_context": user_context,
                "response_style": response_style,
                "auto_create_drafts": auto_create_drafts,
                "email_index": email_index,
            }

            # Simulate progress while making request
            for i in range(30):
                time.sleep(0.1)
                progress_bar.progress((i + 1) / 30)

            # Send a POST request to the Flask backend
            response = requests.post(FLASK_API_URL, json=payload, timeout=120)

            progress_bar.progress(100)

            # Check the response status code
            if response.status_code == 200:
                response_data = response.json()
                result = response_data.get("result")
                duration = response_data.get("duration_seconds")

                with status_container:
                    st.success("✅ Email processing completed successfully!")
                    if duration:
                        st.info(f"⏱️ Duration: {duration:.2f} seconds")

                with results_container:
                    st.header("📋 Processing Results")

                    # Try to parse the result if it's JSON
                    try:
                        if isinstance(result, str):
                            # If result is a JSON string, parse it
                            parsed_result = json.loads(result)
                        else:
                            parsed_result = result

                        if isinstance(parsed_result, dict):
                            # Display structured results
                            if "email_analysis" in parsed_result:
                                st.subheader("📊 Email Analysis")
                                st.write(parsed_result["email_analysis"])

                            if "generated_responses" in parsed_result:
                                st.subheader("💬 Generated Responses")
                                st.write(parsed_result["generated_responses"])
                        else:
                            st.write(parsed_result)
                    except:
                        # If parsing fails, display as text
                        st.write(result)

            elif response.status_code == 400:
                st.error(
                    f"❌ Request Error: {response.json().get('error', 'Unknown error')}"
                )
            else:
                st.error(
                    f"❌ Failed to call backend service: Status Code {response.status_code}"
                )

        except requests.exceptions.ConnectionError:
            st.error(
                "❌ Could not connect to the Flask backend service. Please ensure your Flask server is running at http://localhost:5000"
            )
        except requests.exceptions.Timeout:
            st.error(
                "❌ Request timed out. Email processing is taking longer than expected."
            )
        except Exception as e:
            st.error(f"❌ An unexpected error occurred: {e}")

# Sidebar with additional information
with st.sidebar:
    st.header("ℹ️ About")
    st.write(
        """
    This Email Auto Responder uses CrewAI to:
    
    1. **Analyze** incoming emails for priority and type
    2. **Generate** appropriate professional responses
    3. **Create** draft emails in your Gmail account
    
    The system maintains professional communication standards while saving you time on routine email responses.
    """
    )

    st.header("🔧 Requirements")
    st.write(
        """
    - Gmail API credentials (credentials.json)
    - OpenAI API key
    - MCP server running (port 8750)
    - Flask backend service running
    """
    )

    st.header("🚀 Quick Start")
    st.code(
        """
    # Start the MCP server (Terminal 1)
    uv run mcp_server
    
    # Start the backend service (Terminal 2)
    python src/email_auto_responder_flow/api_server.py
    
    # Run this Streamlit app (Terminal 3)
    streamlit run src/email_auto_responder_flow/app.py
    """
    )

st.markdown("---")
st.markdown("Powered by CrewAI and Streamlit")
