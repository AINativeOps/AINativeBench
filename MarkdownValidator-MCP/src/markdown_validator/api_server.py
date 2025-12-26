from fastapi import FastAPI, UploadFile, File, HTTPException, BackgroundTasks
from pydantic import BaseModel
import os
import json
import sys
import tempfile
import shutil
import uvicorn
from dotenv import load_dotenv
import traceback
from datetime import datetime
import logging

# Configure logging
logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler()],
)

logger = logging.getLogger("markdown_validator_api")

# Load environment variables (ensure at the top)
load_dotenv()

# Import your CrewAI module and utils from main
try:
    from markdown_validator.crew import MarkDownValidatorCrew

    # Import functions from main.py for consistency
    from markdown_validator.main import extract_json_from_markdown_block
except ImportError as e:
    print(f"Error: Could not import required modules. Details: {e}")
    sys.exit(1)

app = FastAPI(
    title="Markdown Validator API",
    description="API for validating Markdown files using CrewAI.",
)


@app.get("/health")
async def health_check():
    """Health check endpoint to confirm if the API server is running properly"""
    try:
        # Check if CrewAI components are available
        crew_available = False
        try:
            _ = MarkDownValidatorCrew()
            crew_available = True
        except Exception as e:
            logger.warning(f"CrewAI initialization test failed: {str(e)}")

        # Return health status
        return {
            "status": "ok",
            "api_version": "1.0.0",
            "timestamp": datetime.now().isoformat(),
            "components": {"api_server": True, "crewai": crew_available},
        }
    except Exception as e:
        logger.error(f"Health check failed: {str(e)}")
        return {"status": "error", "message": str(e)}


class ValidationResult(BaseModel):
    filename: str
    status: str
    message: str
    # Changed validation_report type to dict
    # If CrewAI might return a non-JSON string, you could use Union[dict, str]
    validation_report: dict = None
    error: str = None


@app.post("/validate_markdown/", response_model=ValidationResult)
async def validate_markdown_file(file: UploadFile = File(...)):
    """
    Receives a Markdown file and performs format validation using CrewAI.
    """
    logger.info(
        f"Received validation request for file: {getattr(file, 'filename', 'unknown')}"
    )

    # Check if file was properly uploaded
    if not file:
        logger.error("No file was uploaded")
        raise HTTPException(
            status_code=400,
            detail="No file was uploaded. Please provide a markdown file.",
        )

    # Check file extension
    if not file.filename or not file.filename.lower().endswith((".md", ".markdown")):
        logger.error(f"Invalid file type: {getattr(file, 'filename', 'unknown')}")
        raise HTTPException(
            status_code=400,
            detail="Invalid file type. Only .md or .markdown files are allowed.",
        )

    temp_dir = None
    temp_file_path = None

    try:
        logger.info(f"Starting validation for file: {file.filename}")

        temp_dir = tempfile.mkdtemp()
        temp_file_path = os.path.join(temp_dir, file.filename)
        logger.info(f"Created temp file at: {temp_file_path}")

        with open(temp_file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        logger.info(f"File content copied to temp location")

        # Use the same approach as in main.py
        logger.info("Creating MarkDownValidatorCrew instance...")
        try:
            validator_crew_instance = MarkDownValidatorCrew()
            logger.info("MarkDownValidatorCrew instance created successfully")
        except Exception as crew_init_error:
            logger.error(f"Error creating MarkDownValidatorCrew: {crew_init_error}")
            logger.exception("Full traceback:")
            raise HTTPException(
                status_code=500,
                detail=f"Failed to initialize validator crew: {str(crew_init_error)}",
            )

        inputs = {
            "filename": temp_file_path,
            "query": "Please analyze this markdown file",  # Consistent with main.py
        }
        logger.info(f"Preparing to start validation with inputs: {inputs}")

        # Execute the crew
        try:
            logger.info("Starting CrewAI execution...")
            crew_output = validator_crew_instance.crew().kickoff(inputs=inputs)
            logger.info("CrewAI execution completed successfully")
        except Exception as crew_error:
            logger.error(f"Error during CrewAI execution: {crew_error}")
            logger.exception("Full traceback:")
            raise HTTPException(
                status_code=500,
                detail=f"Error during markdown validation process: {str(crew_error)}",
            )

        logger.info(f"CrewAI output received successfully")

        validation_report_content = None

        # Use the same parsing logic as in main.py
        try:
            if isinstance(crew_output, str):
                # Try direct parsing first
                try:
                    validation_report_content = json.loads(crew_output)
                except json.JSONDecodeError:
                    # Try extracting from markdown block
                    validation_report_content = extract_json_from_markdown_block(
                        crew_output
                    )
                    if validation_report_content is None:
                        validation_report_content = {
                            "content": crew_output,
                            "type": "text",
                        }
            else:
                # Case 2: Object result - focus on 'raw' field specifically
                if hasattr(crew_output, "__dict__"):
                    result_dict = crew_output.__dict__

                    # Prioritize 'raw' field
                    if "raw" in result_dict and isinstance(result_dict["raw"], str):
                        validation_report_content = (
                            extract_json_from_markdown_block(result_dict["raw"])
                        )

                    # Fallback to other common fields
                    if validation_report_content is None:
                        for field_name in ["content", "output", "result", "data"]:
                            if field_name in result_dict and isinstance(
                                result_dict[field_name], str
                            ):
                                validation_report_content = (
                                    extract_json_from_markdown_block(
                                        result_dict[field_name]
                                    )
                                )
                                if validation_report_content is not None:
                                    break

                    # If no JSON extracted, save the object as-is
                    if validation_report_content is None:
                        try:
                            validation_report_content = json.loads(
                                json.dumps(result_dict, default=str)
                            )
                        except (TypeError, ValueError):
                            validation_report_content = {
                                "content": str(crew_output),
                                "type": "object",
                            }
                else:
                    # Handle objects without __dict__
                    str_result = str(crew_output)
                    validation_report_content = extract_json_from_markdown_block(
                        str_result
                    )
                    if validation_report_content is None:
                        validation_report_content = {
                            "content": str_result,
                            "type": "object",
                        }

            if validation_report_content is None:
                raise ValueError(
                    "Could not process crew output into valid JSON format"
                )

        except Exception as e:
            logger.error(f"Error parsing CrewAI output: {e}")
            logger.exception("Full traceback:")
            raise HTTPException(
                status_code=500,
                detail=f"Failed to process validation report: {str(e)}",
            )

        return ValidationResult(
            filename=file.filename,
            status="success",
            message="Markdown file validated successfully.",
            validation_report=validation_report_content,  # Pass the parsed dictionary
        )

    except (
        HTTPException
    ):  # Catch the HTTPException explicitly raised above, no need to print traceback again.
        raise  # Re-raise the HTTPException

    except Exception as e:
        logger.error(f"Unhandled exception during markdown validation: {str(e)}")
        logger.exception("Full traceback:")
        raise HTTPException(
            status_code=500, detail=f"Failed to validate markdown: {str(e)}"
        )
    finally:
        if temp_dir and os.path.exists(temp_dir):
            shutil.rmtree(temp_dir)


# Ensure the application can handle long-running requests
import asyncio
from fastapi.middleware.cors import CORSMiddleware

# Add CORS middleware to allow frontend access
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all origins
    allow_credentials=True,
    allow_methods=["*"],  # Allow all methods
    allow_headers=["*"],  # Allow all headers
)

# Ensure uvicorn runs the application optimally
if __name__ == "__main__":
    print("Starting Markdown Validator API server...")
    # Increase timeout from default of 60 seconds to 600 seconds (10 minutes)
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8000,
        timeout_keep_alive=600,  # Further increase the keep-alive timeout
        log_level="debug",  # Increase log level for debugging
        workers=1,  # Limit to a single worker process to avoid resource contention
        loop="asyncio",  # Explicitly specify asyncio event loop
    )
