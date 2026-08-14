import streamlit as st
import requests
import json

# Set Streamlit page configuration and title
st.set_page_config(page_title="CrewAI Game Builder")
st.title("🎮 CrewAI Game Builder")

st.write("Enter a game description to generate Python game code using CrewAI!")

# Default input values for demonstration
DEFAULT_GAME_DESCRIPTION = """
Build a Pacman game, where the pacman moves up, down, left, right with the use of keyboard arrows. each food dot he eats, he gets a point. ghosts appear at random
times and move randomly and if they hit pacman, it loses a life, he has three lives, then game over. if he finishes all food points in one level, he moves on to the next
level, in which pacman moves faster, and more ghosts appear.
"""

# Input field with pre-filled default value
game_description = st.text_area(
    "Game Description", value=DEFAULT_GAME_DESCRIPTION, height=200
)

# URL for the Flask backend API
FLASK_API_URL = "http://localhost:5000/run_game_crew"

if st.button("Generate Game Code"):
    # Input validation before sending request
    if not game_description:
        st.error("Please enter a game description!")
    else:
        with st.spinner("Generating game code, please wait..."):
            try:
                # Prepare the payload for the Flask API
                payload = {"game_description": game_description}

                # Send a POST request to the Flask backend
                response = requests.post(FLASK_API_URL, json=payload)

                # Check the response status code
                if response.status_code == 200:
                    result = response.json().get("result")
                    st.success("Game code generated successfully!")
                    st.markdown("### Generated Python Game Code:")
                    st.code(result, language="python")
                elif response.status_code == 400:
                    st.error(
                        f"Request Error: {response.json().get('error', 'Unknown error')}"
                    )
                else:
                    st.error(
                        f"Failed to call backend service: Status Code {response.status_code} - {response.text}"
                    )
            except requests.exceptions.ConnectionError:
                st.error(
                    "Could not connect to the Flask backend service. Please ensure your Flask server is running."
                )
            except json.JSONDecodeError:
                st.error("The backend returned a response that is not valid JSON.")
            except Exception as e:
                st.error(f"An unexpected error occurred: {e}")

st.markdown("---")
st.markdown("### Game Examples")
st.markdown("Try these game ideas:")
st.markdown(
    "- **Snake Game**: A classic snake game where the snake grows by eating food"
)
st.markdown("- **Pong Game**: Two paddles hitting a ball back and forth")
st.markdown("- **Tetris**: Falling blocks that need to be arranged")
st.markdown("- **Space Invaders**: Shooting aliens from space")

st.markdown("---")
st.markdown("Powered by CrewAI and Streamlit")
