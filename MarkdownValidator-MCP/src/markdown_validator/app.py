import streamlit as st
import requests
import json
import os

# API Service URL
API_URL = os.getenv(
    "MARKDOWN_VALIDATOR_API_URL", "http://localhost:8000/validate_markdown/"
)

st.set_page_config(
    page_title="Markdown Format Checker", page_icon="📝", layout="centered"
)

st.title("📝 Markdown Format Checker")
st.markdown(
    """
Upload your Markdown file, and let the AI assistant check it for syntax and formatting issues (via the backend API service).
"""
)

uploaded_file = st.file_uploader(
    "Please select a Markdown file (.md)",
    type=["md", "markdown"],
    accept_multiple_files=False,
    help="Only single Markdown file uploads are supported.",
)

if uploaded_file is not None:
    st.info(f"File **'{uploaded_file.name}'** uploaded successfully.")

    # Read file content for preview (optional, if you only send it to API)
    markdown_content_preview = uploaded_file.getvalue().decode("utf-8")
    st.subheader("Preview of Uploaded Markdown Content:")
    st.code(markdown_content_preview, language="markdown")

    st.markdown("---")

    if st.button("Start Markdown Check"):
        if uploaded_file.size == 0:  # Check for empty file
            st.warning(
                "The uploaded Markdown file is empty. Please upload a file with content to check."
            )
        else:
            with st.spinner("Sending file to backend for AI review, please wait..."):
                try:
                    # Prepare file data for requests.post
                    # The requests library can directly handle Streamlit's UploadedFile object
                    # or use the (filename, file_object, content_type) tuple
                    files = {
                        "file": (
                            uploaded_file.name,
                            uploaded_file.getvalue(),
                            uploaded_file.type,
                        )
                    }

                    # Increase request timeout to 5 minutes
                    response = requests.post(API_URL, files=files, timeout=300)
                    response.raise_for_status()  # Raises an HTTPError for 4xx or 5xx status codes

                    api_result = response.json()

                    if api_result.get("status") == "success":
                        st.success("Markdown format check completed!")
                        st.subheader("Validation Report:")

                        # Handle the validation report format from the API server
                        validation_report = api_result.get("validation_report")

                        if validation_report and isinstance(validation_report, dict):
                            # Check if there's a 'content' field (might be from extract_json_from_markdown_block)
                            if (
                                "content" in validation_report
                                and "type" in validation_report
                                and validation_report["type"] in ["text", "object"]
                            ):
                                # This is a text fallback format
                                st.markdown("### Raw Validation Output")
                                st.markdown(validation_report["content"])
                            else:
                                # This is a proper JSON validation report
                                st.json(validation_report)
                        else:
                            st.warning(
                                "The validation report is not in the expected format or is empty. Displaying raw output:"
                            )
                            st.markdown(
                                str(
                                    validation_report
                                    or "No validation report returned."
                                )
                            )
                    else:
                        st.error(
                            f"Backend check failed: {api_result.get('message', 'Unknown error')}"
                        )
                        if api_result.get("error"):
                            st.exception(api_result.get("error"))

                except requests.exceptions.ConnectionError:
                    st.error(
                        f"Unable to connect to backend API service. Please ensure the API service is running at: {API_URL}"
                    )
                    st.info(
                        "You can start the backend API service with the following commands:\n```\ncd /Users/wzr/crewAI-examples/AI-Native-App/markdown_validator\npython -m src.markdown_validator.api_server\n```"
                    )
                except requests.exceptions.Timeout:
                    st.error(
                        "Backend API service response timed out. This may be because CrewAI processing requires more time. Please try increasing the timeout or check backend server logs."
                    )
                except requests.exceptions.RequestException as e:
                    st.error(
                        f"Error occurred while sending request to backend API: {e}"
                    )

                    # More detailed error information
                    if isinstance(e, requests.exceptions.HTTPError):
                        if e.response.status_code == 502:
                            st.error(
                                "Received 502 Bad Gateway error. This usually indicates the backend server is not responding or has crashed. Please check if the backend server is running."
                            )
                        elif e.response.status_code == 504:
                            st.error(
                                "Received 504 Gateway Timeout error. This usually indicates the backend request processing timed out. Consider increasing timeout settings."
                            )
                        elif e.response.status_code >= 500:
                            st.error(
                                "Backend server internal error. Please check server logs for more information."
                            )
                            st.exception(e)  # Display full error trace
                        else:
                            st.exception(e)  # Display full error trace
                except json.JSONDecodeError:
                    st.error(
                        f"Failed to parse JSON response from backend API. Raw response: {response.text}"
                    )
                except Exception as e:
                    st.error(f"An unexpected error occurred: {e}")

else:
    st.info("Please upload your Markdown file to start the check.")

st.markdown("---")
st.caption("Powered by Streamlit and CrewAI. Backend driven by FastAPI.")
