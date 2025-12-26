# src/email_auto_responder_flow/api_server.py
#!/usr/bin/env python
from flask import Flask, request, jsonify
from email_auto_responder_flow.crew import EmailAutoResponderFlow
from dotenv import load_dotenv
from datetime import datetime
import os

# Load environment variables (e.g., API keys)
load_dotenv()

app = Flask(__name__)


@app.route("/process_emails", methods=["POST"])
def process_emails():
    """
    API endpoint to trigger the EmailAutoResponderFlow.
    Expects a JSON payload with email processing configuration.
    """
    try:
        data = request.json

        # Extract parameters from request
        time_filter = data.get("time_filter", "in:inbox")  # No time limit by default
        user_context = data.get("user_context", "")
        response_style = data.get("response_style", "Professional")
        auto_create_drafts = data.get("auto_create_drafts", True)
        email_index = data.get("email_index")

        # Basic input validation
        if not user_context:
            return jsonify({"error": "Missing 'user_context' in request body"}), 400
        
        if email_index is None:
            return jsonify({"error": "Missing 'email_index' in request body. Must specify email index >= 0."}), 400
        
        if not isinstance(email_index, int) or email_index < 0:
            return jsonify({"error": f"'email_index' must be an integer >= 0, got {email_index}. All-email mode has been disabled."}), 400

        # Prepare inputs for the crew
        inputs = {
            "time_filter": time_filter,
            "user_context": user_context,
            "response_style": response_style,
            "auto_create_drafts": auto_create_drafts,
            "email_index": email_index,
            "emails": "",  # Will be populated by the fetch task
            "email_analysis": "",  # Will be populated by the analysis task
        }
        
        start_time = datetime.now()

        # Execute the CrewAI email processing crew with MCP adapter lifecycle management
        crew_instance = EmailAutoResponderFlow()
        try:
            with crew_instance.mcp_adapter as tools:
                crew_result = crew_instance.crew().kickoff(inputs=inputs)
        finally:
            crew_instance.stop()
        
        end_time = datetime.now()
        duration = (end_time - start_time).total_seconds()

        # Process the result
        if hasattr(crew_result, "raw_output"):
            result_to_return = crew_result.raw_output
        else:
            result_to_return = str(crew_result)
        
        # Try to structure the result
        try:
            structured_result = {
                "status": "success",
                "result": result_to_return,
                "configuration": {
                    "time_filter": time_filter,
                    "response_style": response_style,
                    "auto_create_drafts": auto_create_drafts,
                    "email_index": email_index,
                },
                "duration_seconds": duration,
            }
            return jsonify(structured_result)
        except Exception:
            return jsonify({"result": result_to_return})

    except Exception as e:
        # Log the error and return a 500 status code
        print(f"Error during CrewAI kickoff: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/health", methods=["GET"])
def health_check():
    """Health check endpoint"""
    return jsonify({"status": "healthy", "service": "Email Auto Responder API"})


if __name__ == "__main__":
    # Run the Flask development server
    app.run(debug=True, host="0.0.0.0", port=5000)
