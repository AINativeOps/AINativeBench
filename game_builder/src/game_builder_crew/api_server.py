#!/usr/bin/env python
from flask import Flask, request, jsonify
from game_builder_crew.crew import GameBuilderCrew
from dotenv import load_dotenv
from datetime import datetime
from pathlib import Path
import json
import time

# Load environment variables (e.g., API keys)
load_dotenv()

app = Flask(__name__)


@app.route("/run_game_crew", methods=["POST"])
def run_game_crew():
    """
    API endpoint to trigger the GameBuilderCrew.
    Expects a JSON payload with 'game_description'.
    """
    start_time = time.time()

    data = request.json
    game_description = data.get("game_description")

    # Basic input validation
    if not game_description:
        return jsonify({"error": "Missing 'game_description' in request body"}), 400

    inputs = {"game": game_description}

    try:
        # Execute the CrewAI game building crew
        crew_result = GameBuilderCrew().crew().kickoff(inputs=inputs)

        # Calculate execution time
        execution_time = time.time() - start_time

        if hasattr(crew_result, "raw_output"):
            result_to_return = crew_result.raw_output
        else:
            # Fallback: if no raw_output, try converting to string directly
            result_to_return = str(crew_result)

        return jsonify(
            {
                "result": result_to_return,
                "execution_time_seconds": round(execution_time, 3),
                "timestamp": datetime.now().isoformat(),
            }
        )

    except Exception as e:
        # Calculate execution time even for errors
        execution_time = time.time() - start_time

        # Log the error and return a 500 status code
        print(f"Error during CrewAI kickoff: {e}")
        return (
            jsonify(
                {
                    "error": str(e),
                    "execution_time_seconds": round(execution_time, 3),
                    "timestamp": datetime.now().isoformat(),
                }
            ),
            500,
        )


if __name__ == "__main__":
    # Run the Flask development server
    # In production, use a production-ready WSGI server like Gunicorn or uWSGI
    app.run(debug=True, host="0.0.0.0", port=5000)
