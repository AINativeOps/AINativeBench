"""Shakespeare X Post Orchestrator - A2A Architecture

This orchestrator coordinates the three A2A servers to execute the complete
Shakespeare X post generation workflow: topic analysis → content generation → review
with self-evaluation loop for iterative improvement.
"""

import argparse
import asyncio
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional
from uuid import uuid4

import httpx
from dotenv import load_dotenv
from langfuse import Langfuse, get_client
from openinference.instrumentation.crewai import CrewAIInstrumentor
from openinference.instrumentation.litellm import LiteLLMInstrumentor
from opentelemetry.propagate import inject

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from shared.types import XPostMetadata

# Load environment variables (reload to get latest values from A2A servers)
load_dotenv(override=True)

# A2A Server URLs (read from environment)
import os
import logging

TOPIC_ANALYZER_URL = os.getenv("TOPIC_ANALYZER_URL", "http://localhost:10001")
CONTENT_GENERATOR_URL = os.getenv("CONTENT_GENERATOR_URL", "http://localhost:10002")
POST_REVIEWER_URL = os.getenv("POST_REVIEWER_URL", "http://localhost:10003")

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Log configuration
logger.info(f"A2A Server Configuration:")
logger.info(f"  Topic Analyzer: {TOPIC_ANALYZER_URL}")
logger.info(f"  Content Generator: {CONTENT_GENERATOR_URL}")
logger.info(f"  Post Reviewer: {POST_REVIEWER_URL}")

# Initialize Langfuse client (optional)
try:
    langfuse = Langfuse(
        secret_key=os.environ.get("LANGFUSE_SECRET_KEY"),
        public_key=os.environ.get("LANGFUSE_PUBLIC_KEY"),
        host=os.environ.get("LANGFUSE_HOST", "http://localhost:3000"),
    )
    CrewAIInstrumentor().instrument(skip_dep_check=True)
    LiteLLMInstrumentor().instrument()
    logger.info("[Langfuse] Client initialized successfully")
except Exception as e:
    logger.warning(f"[Langfuse] Failed to initialize: {e}")
    langfuse = None


class ShakespeareOrchestrator:
    """Orchestrates the Shakespeare X Post generation workflow using A2A protocol servers."""
    
    def __init__(self, test_case_name: str):
        """Initialize the orchestrator.
        
        Args:
            test_case_name: Name of the test case to run
        """
        self.test_case_name = test_case_name
        self.session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.run_id = f"run_{self.session_id}"
        self.start_time = datetime.now()
        
        # Configuration
        self.max_retries = int(os.getenv("MAX_RETRY_COUNT", "5"))  # Business logic retries (internal loop)
        self.max_crew_retries = int(os.getenv("MAX_CREW_RETRIES", "2"))  # Crew-level retries
        
        # Tracing
        self.trace_id: Optional[str] = None
        
        # State variables
        self.topic = ""
        self.topic_analysis = ""
        self.x_post = ""
        self.feedback = ""
        self.valid = False
        self.retry_count = 0  # Business logic retry count (internal loop)
        self.crew_retry_count = 0  # Crew-level retry count
        
        # HTTP client for A2A communication
        self.client = httpx.AsyncClient(timeout=300.0)
        
        # Get absolute project root path
        self.project_root = Path.cwd().absolute()
        
        logger.info(f"\n{'='*60}")
        logger.info(f"Shakespeare X Post Orchestrator - Test Case: {test_case_name}")
        logger.info(f"Run ID: {self.run_id}")
        logger.info(f"{'='*60}\n")
    
    async def call_a2a_agent(self, url: str, payload: dict, agent_name: str) -> dict:
        """Call an A2A agent via HTTP using JSONRPC protocol.
        
        Args:
            url: Agent server URL
            payload: Request payload
            agent_name: Name for logging
        
        Returns:
            Parsed response data
        """
        logger.info(f"Calling {agent_name}...")
        
        # Create a span for this A2A call if tracing is enabled
        async def _execute_call():
            # Format as JSONRPC request
            request_id = str(uuid4())
            a2a_request = {
                "jsonrpc": "2.0",
                "id": request_id,
                "method": "message/send",
                "params": {
                    "message": {
                        "role": "user",
                        "parts": [{"kind": "text", "text": json.dumps(payload, ensure_ascii=False)}],
                        "messageId": uuid4().hex,
                    }
                },
            }
            
            # Prepare headers with trace propagation (transport layer)
            headers = {"Content-Type": "application/json"}
            if langfuse:
                inject(headers)  # Inject W3C Trace Context headers
                # Log trace propagation for debugging
                if 'traceparent' in headers:
                    logger.debug(f"[Trace] Propagating trace context to {agent_name}: {headers['traceparent'][:50]}...")
                else:
                    logger.warning(f"[Trace] No traceparent header generated for {agent_name}!")
            
            # POST to server root path
            response = await self.client.post(
                url,
                json=a2a_request,
                headers=headers
            )
            response.raise_for_status()
            return response
        
        try:
            # Execute with tracing span
            if langfuse:
                with langfuse.start_as_current_span(name=f"a2a_call_{agent_name.lower().replace(' ', '_')}") as span:
                    try:
                        span.update(metadata={
                            "server_url": url,
                            "agent_name": agent_name,
                        })
                        
                        response = await _execute_call()
                        
                        span.update(metadata={
                            "status_code": response.status_code,
                            "completed": True
                        })
                    except Exception as span_error:
                        # Update span with error info before re-raising
                        span.update(metadata={
                            "error": str(span_error),
                            "error_type": type(span_error).__name__,
                            "completed": False
                        })
                        raise
            else:
                response = await _execute_call()
            
            # Parse JSONRPC response
            result = response.json()
            logger.debug(f"Raw response from {agent_name}: {result}")
            
            # Extract result from JSONRPC response
            if "result" in result:
                message_result = result["result"]
                result_kind = message_result.get("kind", message_result.get("type", "unknown"))
                
                # Handle message type response
                if result_kind == "message":
                    parts = message_result.get("parts", [])
                    if parts:
                        first_part = parts[0]
                        text_content = first_part.get("text", "")
                        data = json.loads(text_content)
                        
                        logger.info(f"✅ {agent_name} completed successfully")
                        return data
                
                # Handle task type response (with artifacts)
                elif result_kind in ("task", "taskResult"):
                    artifacts = message_result.get("artifacts", [])
                    if artifacts:
                        artifact_parts = artifacts[0].get("parts", [])
                        if artifact_parts:
                            text_content = artifact_parts[0].get("text", "")
                            data = json.loads(text_content)
                            
                            logger.info(f"✅ {agent_name} completed successfully")
                            return data
            
            logger.error(f"Could not extract data from response. Result kind: {result.get('result', {}).get('kind', 'N/A')}")
            logger.error(f"Full response structure: {json.dumps(result, indent=2)}")
            raise ValueError(f"Unexpected response format from {agent_name}: result_kind={result.get('result', {}).get('kind', 'unknown')}")
            
        except Exception as e:
            logger.error(f"❌ Error calling {agent_name}: {e}")
            raise
    
    async def analyze_topic(self):
        """Step 1: Analyze the topic to extract insights."""
        logger.info(f"\n🔍 Step 1: Analyzing Topic")
        logger.info(f"Topic: {self.topic[:100]}...")
        
        async def _execute():
            payload = {
                "topic": self.topic
            }
            
            result = await self.call_a2a_agent(TOPIC_ANALYZER_URL, payload, "Topic Analyzer")
            
            # Extract insights
            self.topic_analysis = result.get('insights', '')
            
            logger.info(f"✅ Topic analysis completed")
            logger.info(f"Insights: {self.topic_analysis[:200]}...")
        
        if langfuse:
            with langfuse.start_as_current_span(name="analyze_topic") as span:
                await _execute()
                span.update(metadata={"topic": self.topic[:100]})
        else:
            await _execute()
    
    async def generate_content_with_feedback_loop(self):
        """Step 2-4: Content generation and review loop with self-evaluation."""
        logger.info(f"\n🎭 Step 2: Content Generation with Self-Evaluation Loop")
        logger.info(f"Max retries: {self.max_retries}")
        
        async def _execute():
            for attempt in range(1, self.max_retries + 1):
                logger.info(f"\n📝 Attempt {attempt}/{self.max_retries}")
                
                # Generate content
                logger.info("Generating Shakespeare-style X post...")
                content_payload = {
                    "topic": self.topic,
                    "topic_insights": self.topic_analysis,
                    "feedback": self.feedback or "No previous feedback"
                }
                
                content_result = await self.call_a2a_agent(
                    CONTENT_GENERATOR_URL,
                    content_payload,
                    "Content Generator"
                )
                
                self.x_post = content_result.get('x_post', '')
                logger.info(f"Generated post ({len(self.x_post)} characters): {self.x_post[:100]}...")
                
                # Review content
                logger.info("Reviewing X post quality...")
                review_payload = {
                    "x_post": self.x_post
                }
                
                review_result = await self.call_a2a_agent(
                    POST_REVIEWER_URL,
                    review_payload,
                    "Post Reviewer"
                )
                
                self.valid = review_result.get('valid', False)
                self.feedback = review_result.get('feedback', '')
                self.retry_count = attempt
                
                logger.info(f"Review result: valid={self.valid}")
                if not self.valid:
                    logger.info(f"Feedback: {self.feedback}")
                
                # Check if valid
                if self.valid:
                    logger.info("✅ Validation passed!")
                    break
                else:
                    logger.info(f"🔄 Validation failed, will retry...")
            
            if not self.valid:
                logger.warning(f"⚠️  Max retries ({self.max_retries}) exceeded without validation")
        
        if langfuse:
            with langfuse.start_as_current_span(name="content_generation_loop") as span:
                await _execute()
                span.update(metadata={
                    "retry_count": self.retry_count,
                    "valid": self.valid
                })
        else:
            await _execute()
    
    def save_results(self, output_dir: str):
        """Step 5: Save the X post and metadata."""
        logger.info(f"\n💾 Step 5: Saving Results")
        
        # Create output directory
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)
        
        # Determine filename based on validation status
        if self.valid:
            filename = "x_post.md"
            logger.info("Saving validated X post...")
        else:
            filename = "x_post_failed.md"
            logger.info("Saving best attempt (validation failed)...")
        
        # Save X post
        post_file = output_path / filename
        with open(post_file, "w", encoding="utf-8") as f:
            f.write(f"Topic: {self.topic}\n\n")
            f.write(f"Topic Analysis:\n{self.topic_analysis}\n\n")
            f.write(f"X Post:\n{self.x_post}\n\n")
            f.write(f"---\n")
            f.write(f"Attempts: {self.retry_count}\n")
            f.write(f"Valid: {self.valid}\n")
            f.write(f"Feedback: {self.feedback}\n")
            if not self.valid:
                f.write(f"Status: FAILED - Max retries exceeded\n")
        
        # Save metadata
        end_time = datetime.now()
        duration = (end_time - self.start_time).total_seconds()
        
        metadata = XPostMetadata(
            run_id=self.run_id,
            topic=self.topic,
            status="success" if self.valid else "failed",
            retry_count=self.retry_count,
            max_retries=self.max_retries,
            valid=self.valid,
            start_time=self.start_time.isoformat(),
            end_time=end_time.isoformat(),
            duration_seconds=duration,
            output_directory=output_dir
        )
        
        # Add crew-level retry info to metadata
        metadata_dict = metadata.model_dump()
        metadata_dict["crew_retry_count"] = self.crew_retry_count
        metadata_dict["crew_total_attempts"] = self.crew_retry_count + 1
        metadata_dict["crew_retry_info"] = "No crew retries needed" if self.crew_retry_count == 0 else f"Crew succeeded after {self.crew_retry_count} retry(s)"
        
        metadata_file = output_path / "metadata.json"
        with open(metadata_file, "w", encoding="utf-8") as f:
            json.dump(metadata_dict, f, indent=2, ensure_ascii=False)
        
        logger.info(f"\n{'='*60}")
        logger.info(f"📚 Results Saved!")
        logger.info(f"{'='*60}")
        logger.info(f"Output Directory: {output_dir}")
        logger.info(f"  - X Post: {filename}")
        logger.info(f"  - Metadata: metadata.json")
        logger.info(f"\n📊 Statistics:")
        logger.info(f"  - Crew attempts: {self.crew_retry_count + 1}")
        logger.info(f"  - Internal attempts: {self.retry_count}")
        logger.info(f"  - Validation: {'✅ PASSED' if self.valid else '❌ FAILED'}")
        logger.info(f"  - Duration: {duration:.2f} seconds")
        logger.info(f"  - Character count: {len(self.x_post)}")
        logger.info(f"{'='*60}\n")
    
    async def _run_workflow(self):
        """Internal workflow execution (wrapped by tracing)."""
        # Step 1: Analyze topic
        await self.analyze_topic()
        
        # Step 2-4: Generate and review loop
        await self.generate_content_with_feedback_loop()
        
        # Step 5: Save results (done in run() method)
        logger.info("✅ Shakespeare X Post workflow completed!")
    
    async def _retrieve_and_save_trace(self):
        """Retrieve and save trace data from Langfuse backend."""
        if not self.trace_id:
            return
        
        try:
            # Wait for remote spans to be flushed to backend
            logger.info("[Langfuse] Waiting for remote spans to be flushed...")
            await asyncio.sleep(15)
        except asyncio.CancelledError:
            logger.info("[Langfuse] Trace retrieval cancelled by user")
            return
        except Exception as e:
            logger.warning(f"[Langfuse] Wait interrupted: {e}")
            return
        
        # Create output directory
        session_dir = Path(f"test_results/{self.run_id}")
        session_dir.mkdir(parents=True, exist_ok=True)
        
        # Retry mechanism for trace retrieval
        max_retries = 5
        retry_delay = 3
        
        for attempt in range(max_retries):
            try:
                logger.info(f"[Langfuse] Retrieving trace (attempt {attempt + 1}/{max_retries})...")
                
                langfuse_client = get_client()
                trace = langfuse_client.api.trace.get(self.trace_id)
                
                if trace:
                    # Save to JSON file
                    trace_file = session_dir / "langfuse_trace.json"
                    with open(trace_file, "w", encoding="utf-8") as f:
                        json.dump(
                            trace.dict() if hasattr(trace, "dict") else trace,
                            f, indent=2, ensure_ascii=False, default=str
                        )
                    logger.info(f"[Langfuse] ✅ Trace saved to: {trace_file}")
                    logger.info(f"[Langfuse] Trace ID: {self.trace_id}")
                    return
                    
            except Exception as e:
                if "not found" in str(e).lower() and attempt < max_retries - 1:
                    logger.warning(f"[Langfuse] Trace not ready yet, waiting {retry_delay}s...")
                    await asyncio.sleep(retry_delay)
                else:
                    logger.error(f"[Langfuse] Error retrieving trace: {e}")
        
        logger.warning(f"[Langfuse] Failed to retrieve trace after {max_retries} attempts")
    
    async def run(self, topic: str, output_dir: str):
        """Execute the complete Shakespeare X post generation workflow.
        
        Args:
            topic: Topic for the X post
            output_dir: Output directory for results
        """
        self.topic = topic
        workflow_result = None
        
        try:
            # Execute workflow with tracing and crew-level retry mechanism
            if langfuse:
                try:
                    with langfuse.start_as_current_span(name="shakespeare_x_post_orchestrator") as span:
                        # Store trace ID for later retrieval
                        self.trace_id = span.trace_id
                        logger.info(f"[Langfuse] 🔍 Trace ID: {self.trace_id}")
                        
                        # Add metadata
                        span.update(metadata={
                            "session_id": self.session_id,
                            "run_id": self.run_id,
                            "topic": topic[:100],
                            "max_crew_retries": self.max_crew_retries,
                            "max_internal_retries": self.max_retries,
                        })
                        
                        # Crew-level retry loop
                        while self.crew_retry_count <= self.max_crew_retries and workflow_result is None:
                            try:
                                # Create sub-span for each crew attempt
                                retry_suffix = f" (retry {self.crew_retry_count})" if self.crew_retry_count > 0 else ""
                                span_name = f"crew_execution{retry_suffix}"
                                
                                with langfuse.start_as_current_span(name=span_name) as execution_span:
                                    logger.info(f"[Crew] Starting execution attempt {self.crew_retry_count + 1}/{self.max_crew_retries + 1}")
                                    
                                    # Execute workflow (includes internal retry loop)
                                    await self._run_workflow()
                                    workflow_result = True  # Mark as successful
                                    
                                    logger.info(f"[Crew] Execution attempt {self.crew_retry_count + 1} succeeded")
                                    
                            except Exception as crew_error:
                                self.crew_retry_count += 1
                                error_msg = str(crew_error)
                                logger.error(f"[Crew] Execution attempt {self.crew_retry_count} failed: {error_msg}")
                                
                                # Check if we should retry
                                if self.crew_retry_count <= self.max_crew_retries:
                                    logger.info(f"[Crew] Retrying... (attempt {self.crew_retry_count + 1}/{self.max_crew_retries + 1})")
                                    # Reset state for retry
                                    self.topic_analysis = ""
                                    self.x_post = ""
                                    self.feedback = ""
                                    self.valid = False
                                    self.retry_count = 0
                                else:
                                    logger.error(f"[Crew] Max retries ({self.max_crew_retries}) reached. Giving up.")
                                    raise crew_error
                        
                        # Update completion status
                        span.update(metadata={
                            "completed": True,
                            "crew_retry_count": self.crew_retry_count,
                            "crew_total_attempts": self.crew_retry_count + 1,
                            "internal_retry_count": self.retry_count,
                            "valid": self.valid,
                            "post_length": len(self.x_post)
                        })
                except Exception as span_error:
                    logger.error(f"[Langfuse] Failed to create main span: {span_error}")
                    # Don't execute fallback to avoid creating new traces
                    # The error will be handled by the outer exception handler
                    raise
            else:
                # No tracing available, execute with simple crew retry
                while self.crew_retry_count <= self.max_crew_retries and workflow_result is None:
                    try:
                        logger.info(f"[Crew] Starting execution attempt {self.crew_retry_count + 1}/{self.max_crew_retries + 1}")
                        await self._run_workflow()
                        workflow_result = True
                        logger.info(f"[Crew] Execution attempt {self.crew_retry_count + 1} succeeded")
                    except Exception as crew_error:
                        self.crew_retry_count += 1
                        logger.error(f"[Crew] Execution attempt {self.crew_retry_count} failed: {str(crew_error)}")
                        if self.crew_retry_count <= self.max_crew_retries:
                            logger.info(f"[Crew] Retrying... (attempt {self.crew_retry_count + 1}/{self.max_crew_retries + 1})")
                            self.topic_analysis = ""
                            self.x_post = ""
                            self.feedback = ""
                            self.valid = False
                            self.retry_count = 0
                        else:
                            raise crew_error
            
        except Exception as e:
            logger.error(f"❌ Workflow failed: {e}", exc_info=True)
            raise
        
        finally:
            # Save results
            self.save_results(output_dir)
            
            # Flush Langfuse data
            if langfuse:
                logger.info("[Langfuse] Flushing trace data...")
                langfuse.flush()
                await asyncio.sleep(1.0)
            
            # Retrieve and save trace data
            if self.trace_id:
                await self._retrieve_and_save_trace()
            
            await self.client.aclose()


def load_test_case(test_case_file: str) -> dict:
    """Load test case from JSON file."""
    # Handle both 'test_cases/case_name.json' and 'case_name.json' formats
    test_case_path = Path(test_case_file)
    
    # If path doesn't exist and doesn't start with 'test_cases/', prepend it
    if not test_case_path.exists() and not str(test_case_path).startswith('test_cases'):
        test_case_path = Path("test_cases") / test_case_file
    
    if not test_case_path.exists():
        raise FileNotFoundError(f"Test case not found: {test_case_path}")
    
    with open(test_case_path, "r", encoding="utf-8") as f:
        test_case = json.load(f)
    
    # Validate required fields
    if "topic" not in test_case:
        raise ValueError("Test case missing required field: topic")
    
    return test_case


async def main_async(test_case_file: str):
    """Main async entry point."""
    logger.info(f"Loading test case: {test_case_file}")
    test_case = load_test_case(test_case_file)
    
    logger.info(f"Starting Shakespeare X Post Generation Workflow")
    logger.info(f"Topic: {test_case['topic'][:100]}...")
    
    orchestrator = ShakespeareOrchestrator(Path(test_case_file).stem)
    
    # Create output directory
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_dir = f"test_results/run_{timestamp}"
    
    await orchestrator.run(
        topic=test_case["topic"],
        output_dir=output_dir
    )
    
    logger.info("Shakespeare X Post Generation Workflow Completed!")


def main(argv: list[str] | None = None):
    """Main entry point for the orchestrator."""
    parser = argparse.ArgumentParser(
        description="Shakespeare X Post Orchestrator - Coordinates A2A agents to generate X posts"
    )
    parser.add_argument(
        "test_case",
        type=str,
        help="Test case name (e.g., 'case_flying_cars' for case_flying_cars.json)"
    )
    
    args = parser.parse_args(argv)
    
    # Add .json extension if not present
    test_case_file = args.test_case
    if not test_case_file.endswith('.json'):
        test_case_file += '.json'
    
    # Run async workflow
    asyncio.run(main_async(test_case_file))


if __name__ == '__main__':
    main()

