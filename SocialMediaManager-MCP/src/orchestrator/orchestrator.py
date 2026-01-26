"""Shakespeare X Post Orchestrator - Pure CrewAI Implementation

This orchestrator coordinates three CrewAI agents to execute the complete
Shakespeare X post generation workflow: topic analysis → content generation → review
with self-evaluation loop for iterative improvement.
"""

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Optional
from dotenv import load_dotenv
from langfuse import Langfuse, get_client
from openinference.instrumentation.crewai import CrewAIInstrumentor
from openinference.instrumentation.litellm import LiteLLMInstrumentor

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from shared.types import XPostMetadata
from crews.topic_analyzer.topic_analyzer_crew import TopicAnalyzerCrew
from crews.content_generator.shakespeare_generator_crew import ShakespeareGeneratorCrew
from crews.post_reviewer.post_review_crew import PostReviewCrew
from crews.crewai_memory_tracing import setup_memory_tracing

# Load environment variables
load_dotenv()

import os
import logging

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Initialize Langfuse client
try:
    langfuse = Langfuse(
        secret_key=os.environ.get("LANGFUSE_SECRET_KEY"),
        public_key=os.environ.get("LANGFUSE_PUBLIC_KEY"),
        host=os.environ.get("LANGFUSE_HOST", "http://localhost:3001"),
    )
    CrewAIInstrumentor().instrument(skip_dep_check=True)
    LiteLLMInstrumentor().instrument()
    setup_memory_tracing(langfuse)
    logger.info("[Langfuse] Client initialized with memory tracing")
except Exception as e:
    logger.warning(f"[Langfuse] Failed to initialize: {e}")
    langfuse = None


class ShakespeareOrchestrator:
    """Orchestrates the Shakespeare X Post generation workflow using direct CrewAI agents."""
    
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
        
        # Crew instances will be created on-demand
        
        # Get absolute project root path
        self.project_root = Path.cwd().absolute()
        
        logger.info(f"\n{'='*60}")
        logger.info(f"Shakespeare X Post Orchestrator - Test Case: {test_case_name}")
        logger.info(f"Run ID: {self.run_id}")
        logger.info(f"{'='*60}\n")
    
    
    def analyze_topic(self):
        """Step 1: Analyze the topic to extract insights."""
        logger.info(f"\n🔍 Step 1: Analyzing Topic")
        logger.info(f"Topic: {self.topic[:100]}...")
        
        def _execute():
            crew = TopicAnalyzerCrew()
            try:
                with crew.mcp_adapter as tools:
                    result = crew.crew().kickoff(inputs={"topic": self.topic})
                
                # Extract insights
                self.topic_analysis = result.raw if hasattr(result, 'raw') else str(result)
                
                logger.info(f"✅ Topic analysis completed")
                logger.info(f"Insights: {self.topic_analysis[:200]}...")
            finally:
                crew.stop()
        
        # Execute with tracing
        if langfuse:
            try:
                with langfuse.start_as_current_span(name="topic_analysis") as span:
                    try:
                        _execute()
                        span.update(metadata={
                            "topic": self.topic[:100],
                            "insights_length": len(self.topic_analysis),
                            "completed": True
                        })
                        logger.info(f"[Langfuse] Topic analysis span created")
                    except Exception as exec_error:
                        # Update span with error before re-raising
                        span.update(metadata={
                            "topic": self.topic[:100],
                            "error": str(exec_error),
                            "error_type": type(exec_error).__name__,
                            "completed": False
                        })
                        logger.error(f"[Langfuse] Topic analysis failed: {exec_error}")
                        raise
            except Exception as span_error:
                logger.error(f"[Langfuse] Failed to create span: {span_error}")
                # Don't execute fallback to avoid creating new traces
                # The error will be handled by the outer exception handler
                raise
        else:
            _execute()
    
    def generate_content_with_feedback_loop(self):
        """Step 2-4: Content generation and review loop with self-evaluation."""
        logger.info(f"\n🎭 Step 2: Content Generation with Self-Evaluation Loop")
        logger.info(f"Max retries: {self.max_retries}")
        
        def _execute():
            for attempt in range(1, self.max_retries + 1):
                logger.info(f"\n📝 Attempt {attempt}/{self.max_retries}")
                
                # Generate content
                logger.info("Generating Shakespeare-style X post...")
                content_crew = ShakespeareGeneratorCrew()
                try:
                    with content_crew.mcp_adapter as tools:
                        content_result = content_crew.crew().kickoff(
                            inputs={
                                "topic": self.topic,
                                "topic_insights": self.topic_analysis,
                                "feedback": self.feedback or "No previous feedback"
                            }
                        )
                    
                    self.x_post = content_result.raw if hasattr(content_result, 'raw') else str(content_result)
                    logger.info(f"Generated post ({len(self.x_post)} characters): {self.x_post[:100]}...")
                finally:
                    content_crew.stop()
                
                # Review content
                logger.info("Reviewing X post quality...")
                review_crew = PostReviewCrew()
                try:
                    with review_crew.mcp_adapter as tools:
                        review_result = review_crew.crew().kickoff(
                            inputs={"x_post": self.x_post}
                        )
                    
                    # Extract validation result
                    if hasattr(review_result, 'pydantic') and review_result.pydantic:
                        self.valid = review_result.pydantic.valid
                        self.feedback = review_result.pydantic.feedback or ""
                    elif hasattr(review_result, 'raw'):
                        import json
                        try:
                            raw_content = str(review_result.raw).strip()
                            if raw_content.startswith('{') and raw_content.endswith('}'):
                                parsed = json.loads(raw_content)
                                self.valid = parsed.get("valid", False)
                                self.feedback = parsed.get("feedback", "")
                            else:
                                self.valid = False
                                self.feedback = "Unable to parse review result"
                        except json.JSONDecodeError:
                            self.valid = False
                            self.feedback = "Failed to parse review output"
                    else:
                        self.valid = False
                        self.feedback = "Review output format unknown"
                finally:
                    review_crew.stop()
                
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
        
        # Execute with tracing
        if langfuse:
            try:
                with langfuse.start_as_current_span(name="content_generation_loop") as span:
                    try:
                        _execute()
                        span.update(metadata={
                            "retry_count": self.retry_count,
                            "valid": self.valid,
                            "max_retries": self.max_retries,
                            "post_length": len(self.x_post),
                            "completed": True
                        })
                        logger.info(f"[Langfuse] Content generation loop span created")
                    except Exception as exec_error:
                        # Update span with error before re-raising
                        span.update(metadata={
                            "retry_count": self.retry_count,
                            "valid": self.valid,
                            "error": str(exec_error),
                            "error_type": type(exec_error).__name__,
                            "completed": False
                        })
                        logger.error(f"[Langfuse] Content generation loop failed: {exec_error}")
                        raise
            except Exception as span_error:
                logger.error(f"[Langfuse] Failed to create span: {span_error}")
                # Don't execute fallback to avoid creating new traces
                # The error will be handled by the outer exception handler
                raise
        else:
            _execute()
    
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
    
    def _run_workflow(self):
        """Internal workflow execution (wrapped by tracing)."""
        # Step 1: Analyze topic
        self.analyze_topic()
        
        # Step 2-4: Generate and review loop
        self.generate_content_with_feedback_loop()
        
        # Step 5: Save results (done in run() method)
        logger.info("✅ Shakespeare X Post workflow completed!")
    
    def run(self, topic: str, output_dir: str):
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
                                    self._run_workflow()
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
                        self._run_workflow()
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
            
            # Retrieve and save trace
            if self.trace_id:
                self._retrieve_and_save_trace(output_dir)
    
    def _retrieve_and_save_trace(self, output_dir: str):
        """Retrieve and save trace data from Langfuse backend."""
        if not langfuse or not self.trace_id:
            logger.info("[Langfuse] No trace ID available - skipping trace retrieval")
            
            # Create no_trace_info.txt
            output_path = Path(output_dir)
            no_trace_file = output_path / "no_trace_info.txt"
            with open(no_trace_file, "w", encoding="utf-8") as f:
                f.write("No trace ID was generated during execution.\n")
                f.write("Possible reasons:\n")
                f.write("1. Langfuse span creation failed\n")
                f.write("2. Environment variables not properly set\n")
                f.write("3. Langfuse service unavailable\n")
                f.write(f"Timestamp: {datetime.now().isoformat()}\n")
            return
        
        logger.info(f"[Langfuse] Attempting to retrieve trace: {self.trace_id}")
        
        max_retries = 5
        retry_delay = 2
        output_path = Path(output_dir)
        
        for attempt in range(max_retries):
            try:
                logger.info(f"[Langfuse] Retrieval attempt {attempt + 1}/{max_retries}...")
                
                # Get authenticated client
                langfuse_client = get_client()
                trace = langfuse_client.api.trace.get(self.trace_id)
                
                if trace:
                    # Save trace data to JSON
                    trace_file = output_path / "langfuse_trace.json"
                    with open(trace_file, "w", encoding="utf-8") as f:
                        json.dump(
                            trace.dict() if hasattr(trace, "dict") else trace,
                            f,
                            indent=2,
                            ensure_ascii=False,
                            default=str
                        )
                    
                    logger.info(f"[Langfuse] ✅ Trace saved successfully: {trace_file}")
                    logger.info(f"[Langfuse] View trace at: {os.getenv('LANGFUSE_HOST', 'http://localhost:3001')}/trace/{self.trace_id}")
                    return
                    
            except Exception as e:
                error_msg = str(e)
                is_not_found = "NotFoundError" in str(type(e)) or "not found" in error_msg.lower()
                
                if is_not_found and attempt < max_retries - 1:
                    logger.warning(f"[Langfuse] Trace not yet available, waiting {retry_delay}s before retry...")
                    time.sleep(retry_delay)
                    continue
                
                # Last attempt or non-NotFound error
                if attempt == max_retries - 1:
                    logger.error(f"[Langfuse] Failed to retrieve trace after {max_retries} attempts")
                    
                    # Save error information
                    error_file = output_path / "langfuse_trace_error.txt"
                    with open(error_file, "w", encoding="utf-8") as f:
                        f.write(f"Trace ID: {self.trace_id}\n")
                        f.write(f"Max retries attempted: {max_retries}\n")
                        f.write(f"Final error type: {type(e).__name__}\n")
                        f.write(f"Final error message: {error_msg}\n")
                        f.write(f"Timestamp: {datetime.now().isoformat()}\n")
                        f.write(f"Possible cause: Trace not yet propagated to Langfuse backend\n")
                    
                    logger.info(f"[Langfuse] Error details saved to: {error_file}")
                    return
                else:
                    logger.warning(f"[Langfuse] Error on attempt {attempt + 1}: {error_msg}")
                    time.sleep(retry_delay)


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


def main_sync(test_case_file: str):
    """Main synchronous entry point."""
    logger.info(f"Loading test case: {test_case_file}")
    test_case = load_test_case(test_case_file)
    
    logger.info(f"Starting Shakespeare X Post Generation Workflow")
    logger.info(f"Topic: {test_case['topic'][:100]}...")
    
    orchestrator = ShakespeareOrchestrator(Path(test_case_file).stem)
    
    # Create output directory
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_dir = f"test_results/run_{timestamp}"
    
    orchestrator.run(
        topic=test_case["topic"],
        output_dir=output_dir
    )
    
    logger.info("Shakespeare X Post Generation Workflow Completed!")


def main(argv: list[str] | None = None):
    """Main entry point for the orchestrator."""
    parser = argparse.ArgumentParser(
        description="Shakespeare X Post Orchestrator - Coordinates CrewAI agents to generate X posts"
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
    
    # Run synchronous workflow
    main_sync(test_case_file)


if __name__ == '__main__':
    main()

