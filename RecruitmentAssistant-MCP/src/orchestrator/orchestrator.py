"""Orchestrator for Recruitment Platform

Coordinates the three Crew instances to execute the complete recruitment workflow.
"""

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv
import os
import logging

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from shared.types import RecruitmentMetadata
from test_cases.test_case_loader import TestCaseLoader

# Import Crew classes directly
from crews.job_analysis_server.job_analysis_crew import JobAnalysisCrew
from crews.candidate_evaluation_server.candidate_evaluation_crew import CandidateEvaluationCrew
from crews.interview_communication_server.interview_communication_crew import InterviewCommunicationCrew
from crews.crewai_memory_tracing import setup_memory_tracing

# Langfuse Tracing imports
from langfuse import Langfuse, get_client
from openinference.instrumentation.crewai import CrewAIInstrumentor
from openinference.instrumentation.litellm import LiteLLMInstrumentor

# Load environment variables
load_dotenv(override=True)

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Initialize Langfuse client and instrumentation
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


class RecruitmentOrchestrator:
    """Orchestrates the Recruitment workflow using direct Crew calls."""
    
    def __init__(self, test_case_name: str):
        """Initialize the orchestrator."""
        self.test_case_name = test_case_name
        self.session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.run_id = f"run_{self.session_id}"
        self.start_time = datetime.now().isoformat()
        
        # Tracing
        self.trace_id = None
        
        # Retry configuration
        self.max_crew_retries = int(os.getenv("MAX_CREW_RETRIES", "2"))
        self.crew_retry_count = 0  # Orchestrator-level retry counter
        self.workflow_result = None  # Track workflow execution status
        
        # Recruitment data
        self.job_data: dict = {}
        self.job_analysis_result: str = ""
        self.candidate_evaluation_result: str = ""
        self.interview_communication_result: str = ""
        
        # Project root path
        self.project_root = Path.cwd().absolute()
        
        # Initialize test case loader
        self.test_case_loader = TestCaseLoader(self.project_root / "test_cases")
        
        logger.info(f"\n{'='*60}")
        logger.info(f"Recruitment Orchestrator - Test Case: {test_case_name}")
        logger.info(f"Run ID: {self.run_id}")
        logger.info(f"{'='*60}\n")
    
    def _reset_state(self):
        """Reset workflow state before retry."""
        self.workflow_result = None
        self.job_analysis_result = ""
        self.candidate_evaluation_result = ""
        self.interview_communication_result = ""
    
    def load_test_case(self):
        """Load test case using TestCaseLoader."""
        self.job_data = self.test_case_loader.load_test_case(self.test_case_name)
        
        logger.info(f"✅ Loaded test case: {self.test_case_name}")
        logger.info(f"   Position: {self.job_data.get('job_title', 'Unknown')}")
        logger.info(f"   Company: {self.job_data.get('company_name', 'Unknown')}")
        logger.info(f"   Candidates: {len(self.job_data.get('candidates_pool', []))}")
    
    
    def analyze_job(self):
        """Step 1: Analyze job requirements."""
        logger.info(f"\n📋 Step 1: Job Requirements Analysis")
        
        def _execute():
            inputs = {
                "job_title": self.job_data.get("job_title"),
                "company_name": self.job_data.get("company_name"),
                "industry": self.job_data.get("industry"),
                "description": self.job_data.get("description"),
                "technical_requirements": self.job_data.get("technical_requirements", []),
                "experience_requirements": self.job_data.get("experience_requirements", []),
                "key_skills": self.job_data.get("key_skills"),
                "experience_level": self.job_data.get("experience_level"),
            }
            
            # Create Crew instance and execute
            crew_instance = JobAnalysisCrew()
            try:
                with crew_instance.mcp_adapter as tools:
                    result = crew_instance.crew().kickoff(inputs=inputs)
                
                # Extract result
                if hasattr(result, 'raw_output'):
                    self.job_analysis_result = str(result.raw_output)
                elif hasattr(result, 'result'):
                    self.job_analysis_result = str(result.result)
                else:
                    self.job_analysis_result = str(result)
                
                logger.info(f"✅ Job analysis completed")
            finally:
                crew_instance.stop()
        
        if langfuse:
            with langfuse.start_as_current_span(name="analyze_job") as span:
                try:
                    _execute()
                    span.update(metadata={
                        "job_title": self.job_data.get("job_title"),
                        "company_name": self.job_data.get("company_name"),
                        "completed": True
                    })
                except Exception as exec_error:
                    span.update(metadata={
                        "error": str(exec_error),
                        "error_type": type(exec_error).__name__,
                        "completed": False
                    })
                    raise
        else:
            _execute()
    
    def evaluate_candidates(self):
        """Step 2: Evaluate all candidates."""
        logger.info(f"\n👥 Step 2: Candidate Evaluation")
        
        def _execute():
            inputs = {
                "job_title": self.job_data.get("job_title"),
                "company_name": self.job_data.get("company_name"),
                "job_analysis_result": self.job_analysis_result,
                "candidates_pool": self.job_data.get("candidates_pool", []),
            }
            
            # Create Crew instance and execute
            crew_instance = CandidateEvaluationCrew()
            try:
                with crew_instance.mcp_adapter as tools:
                    result = crew_instance.crew().kickoff(inputs=inputs)
                
                # Extract result
                if hasattr(result, 'raw_output'):
                    self.candidate_evaluation_result = str(result.raw_output)
                elif hasattr(result, 'result'):
                    self.candidate_evaluation_result = str(result.result)
                else:
                    self.candidate_evaluation_result = str(result)
                
                logger.info(f"✅ Candidate evaluation completed")
            finally:
                crew_instance.stop()
        
        if langfuse:
            with langfuse.start_as_current_span(name="evaluate_candidates") as span:
                try:
                    _execute()
                    span.update(metadata={
                        "candidates_count": len(self.job_data.get("candidates_pool", [])),
                        "completed": True
                    })
                except Exception as exec_error:
                    span.update(metadata={
                        "error": str(exec_error),
                        "error_type": type(exec_error).__name__,
                        "completed": False
                    })
                    raise
        else:
            _execute()
    
    def prepare_interviews(self):
        """Step 3: Prepare interview materials."""
        logger.info(f"\n💬 Step 3: Interview Communication Preparation")
        
        def _execute():
            inputs = {
                "job_title": self.job_data.get("job_title"),
                "company_name": self.job_data.get("company_name"),
                "job_analysis_result": self.job_analysis_result,
                "candidate_evaluation_result": self.candidate_evaluation_result,
            }
            
            # Create Crew instance and execute
            crew_instance = InterviewCommunicationCrew()
            try:
                with crew_instance.mcp_adapter as tools:
                    result = crew_instance.crew().kickoff(inputs=inputs)
                
                # Extract result
                if hasattr(result, 'raw_output'):
                    self.interview_communication_result = str(result.raw_output)
                elif hasattr(result, 'result'):
                    self.interview_communication_result = str(result.result)
                else:
                    self.interview_communication_result = str(result)
                
                logger.info(f"✅ Interview preparation completed")
            finally:
                crew_instance.stop()
        
        if langfuse:
            with langfuse.start_as_current_span(name="prepare_interviews") as span:
                try:
                    _execute()
                    span.update(metadata={
                        "job_title": self.job_data.get("job_title"),
                        "completed": True
                    })
                except Exception as exec_error:
                    span.update(metadata={
                        "error": str(exec_error),
                        "error_type": type(exec_error).__name__,
                        "completed": False
                    })
                    raise
        else:
            _execute()
    
    def save_results(self):
        """Step 4: Save the complete results."""
        logger.info(f"\n💾 Step 4: Saving Results")
        
        # Create output directory
        output_dir = self.project_root / "test_results" / self.run_id
        output_dir.mkdir(parents=True, exist_ok=True)
        
        reports_dir = output_dir / "reports"
        reports_dir.mkdir(exist_ok=True)
        
        # Save job analysis report
        job_analysis_file = reports_dir / "1_job_requirements_analysis.md"
        with open(job_analysis_file, "w", encoding="utf-8") as f:
            f.write(f"# Job Requirements Analysis\n\n")
            f.write(f"**Position**: {self.job_data.get('job_title')}\n")
            f.write(f"**Company**: {self.job_data.get('company_name')}\n\n")
            f.write(self.job_analysis_result)
        
        # Save candidate evaluation report
        candidate_eval_file = reports_dir / "2_candidate_evaluation_report.md"
        with open(candidate_eval_file, "w", encoding="utf-8") as f:
            f.write(f"# Candidate Evaluation Report\n\n")
            f.write(f"**Position**: {self.job_data.get('job_title')}\n")
            f.write(f"**Candidates**: {len(self.job_data.get('candidates_pool', []))}\n\n")
            f.write(self.candidate_evaluation_result)
        
        # Save interview materials
        interview_materials_file = reports_dir / "3_interview_materials.md"
        with open(interview_materials_file, "w", encoding="utf-8") as f:
            f.write(f"# Interview Materials\n\n")
            f.write(f"**Position**: {self.job_data.get('job_title')}\n\n")
            f.write(self.interview_communication_result)
        
        # Save combined report
        combined_report_file = reports_dir / "recruitment_report.md"
        with open(combined_report_file, "w", encoding="utf-8") as f:
            f.write(f"# Recruitment Campaign Report\n\n")
            f.write(f"**Position**: {self.job_data.get('job_title')}\n")
            f.write(f"**Company**: {self.job_data.get('company_name')}\n")
            f.write(f"**Generated**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
            f.write(f"## 1. Job Requirements Analysis\n\n{self.job_analysis_result}\n\n")
            f.write(f"## 2. Candidate Evaluation\n\n{self.candidate_evaluation_result}\n\n")
            f.write(f"## 3. Interview Materials\n\n{self.interview_communication_result}\n")
        
        # Save metadata
        metadata = RecruitmentMetadata(
            run_id=self.run_id,
            test_case=self.test_case_name,
            job_title=self.job_data.get("job_title", ""),
            company_name=self.job_data.get("company_name", ""),
            candidates_count=len(self.job_data.get("candidates_pool", [])),
            execution_time_seconds=round((datetime.now().timestamp() - datetime.fromisoformat(self.start_time).timestamp()), 3),
            status="success",
            timestamp=datetime.now().isoformat()
        )
        
        metadata_file = output_dir / "metadata.json"
        with open(metadata_file, "w", encoding="utf-8") as f:
            metadata_dict = metadata.dict()
            # Add trace_id and retry info to metadata
            metadata_dict["trace_id"] = self.trace_id if self.trace_id else "No trace ID available"
            metadata_dict["crew_retry_count"] = self.crew_retry_count
            metadata_dict["crew_total_attempts"] = self.crew_retry_count + 1
            metadata_dict["crew_retry_info"] = "No crew retries needed" if self.crew_retry_count == 0 else f"Crew succeeded after {self.crew_retry_count} retry(s)"
            json.dump(metadata_dict, f, indent=2, ensure_ascii=False)
        
        logger.info(f"\n{'='*60}")
        logger.info(f"📚 Recruitment Results Successfully Saved!")
        logger.info(f"{'='*60}")
        logger.info(f"Output Directory: {output_dir}")
        logger.info(f"  - Job Analysis: 1_job_requirements_analysis.md")
        logger.info(f"  - Candidate Evaluation: 2_candidate_evaluation_report.md")
        logger.info(f"  - Interview Materials: 3_interview_materials.md")
        logger.info(f"  - Combined Report: recruitment_report.md")
        logger.info(f"  - Metadata: metadata.json")
        logger.info(f"{'='*60}")
        
        # Execution statistics
        duration = (datetime.now().timestamp() - datetime.fromisoformat(self.start_time).timestamp())
        logger.info(f"\n📊 Orchestrator Execution Statistics:")
        logger.info(f"  - Crew attempts: {self.crew_retry_count + 1}")
        logger.info(f"  - Status: {'✅ SUCCESS' if self.workflow_result else '❌ FAILED'}")
        logger.info(f"  - Duration: {duration:.2f} seconds")
        if self.crew_retry_count > 0:
            logger.info(f"  - Retry info: Succeeded after {self.crew_retry_count} crew retry(s)")
        if self.trace_id:
            logger.info(f"  - Trace ID: {self.trace_id}")
        logger.info(f"{'='*60}\n")
    
    def run(self):
        """Execute the complete recruitment workflow."""
        self.workflow_result = None  # Reset at start
        
        try:
            if langfuse:
                # Create root trace and main span with retry mechanism
                try:
                    with langfuse.start_as_current_span(name="recruitment_orchestrator") as span:
                        # Store trace ID for later retrieval
                        self.trace_id = span.trace_id
                        logger.info(f"[Langfuse] Trace created with ID: {self.trace_id}")
                        
                        # Add metadata
                        span.update(metadata={
                            "test_case": self.test_case_name,
                            "max_crew_retries": self.max_crew_retries,
                        })
                        
                        # Retry loop for crew execution
                        while self.crew_retry_count <= self.max_crew_retries and self.workflow_result is None:
                            try:
                                # Create sub-span for each attempt
                                retry_suffix = f" (retry {self.crew_retry_count})" if self.crew_retry_count > 0 else ""
                                span_name = f"crew_execution{retry_suffix}"
                                
                                with langfuse.start_as_current_span(name=span_name) as execution_span:
                                    logger.info(f"[Crew] Starting execution attempt {self.crew_retry_count + 1}/{self.max_crew_retries + 1}")
                                    
                                    # Execute workflow
                                    self._run_workflow()
                                    self.workflow_result = True  # Mark as successful
                                    
                                    logger.info(f"[Crew] Execution attempt {self.crew_retry_count + 1} succeeded")
                                    
                            except Exception as crew_error:
                                self.crew_retry_count += 1
                                error_msg = str(crew_error)
                                logger.error(f"[Crew] Execution attempt {self.crew_retry_count} failed: {error_msg}")
                                
                                # Check if we should retry
                                if self.crew_retry_count <= self.max_crew_retries:
                                    logger.info(f"[Crew] Retrying... (attempt {self.crew_retry_count + 1}/{self.max_crew_retries + 1})")
                                    # Reset state for retry
                                    self._reset_state()
                                else:
                                    logger.error(f"[Crew] Max retries ({self.max_crew_retries}) reached. Giving up.")
                                    raise crew_error
                        
                        # Update completion status
                        span.update(metadata={
                            "completed": True,
                            "crew_retry_count": self.crew_retry_count,
                            "crew_total_attempts": self.crew_retry_count + 1,
                        })
                except Exception as span_error:
                    logger.error(f"[Langfuse] Failed to create main span: {span_error}")
                    # Don't execute fallback to avoid creating new traces
                    # The error will be handled by the outer exception handler
                    raise
            else:
                # No tracing available, execute with simple retry
                while self.crew_retry_count <= self.max_crew_retries and self.workflow_result is None:
                    try:
                        logger.info(f"[Crew] Starting execution attempt {self.crew_retry_count + 1}/{self.max_crew_retries + 1}")
                        self._run_workflow()
                        self.workflow_result = True
                        logger.info(f"[Crew] Execution attempt {self.crew_retry_count + 1} succeeded")
                    except Exception as crew_error:
                        self.crew_retry_count += 1
                        logger.error(f"[Crew] Execution attempt {self.crew_retry_count} failed: {str(crew_error)}")
                        if self.crew_retry_count <= self.max_crew_retries:
                            logger.info(f"[Crew] Retrying... (attempt {self.crew_retry_count + 1}/{self.max_crew_retries + 1})")
                            self._reset_state()
                        else:
                            raise crew_error
                
        except Exception as e:
            logger.error(f"❌ Workflow failed: {e}", exc_info=True)
            raise
        finally:
            # Flush trace data
            if langfuse:
                try:
                    langfuse.flush()
                    logger.debug("[Langfuse] Trace data flushed")
                except Exception as flush_error:
                    logger.warning(f"[Langfuse] Failed to flush trace: {flush_error}")
            
            # Retrieve and save trace
            if self.trace_id:
                self._retrieve_and_save_trace()
    
    def _run_workflow(self):
        """Internal method: Execute the workflow steps."""
        # Load test case
        self.load_test_case()
        
        # Step 1: Analyze job
        self.analyze_job()
        
        # Step 2: Evaluate candidates
        self.evaluate_candidates()
        
        # Step 3: Prepare interviews
        self.prepare_interviews()
        
        # Step 4: Save results
        self.save_results()
        
        logger.info("✅ Recruitment workflow completed successfully!")
    
    def _retrieve_and_save_trace(self):
        """Retrieve trace data from Langfuse and save to local file."""
        if not self.trace_id:
            logger.warning("[Langfuse] No trace ID available")
            return
        
        output_dir = self.project_root / "test_results" / self.run_id
        output_dir.mkdir(parents=True, exist_ok=True)
        
        max_retries = 5
        retry_delay = 2  # seconds
        trace_saved = False
        
        logger.info(f"[Langfuse] Attempting to retrieve trace: {self.trace_id}")
        
        for attempt in range(max_retries):
            try:
                logger.info(f"[Langfuse] Retrieval attempt {attempt + 1}/{max_retries}...")
                
                # Use get_client() to get authenticated client
                langfuse_client = get_client()
                trace = langfuse_client.api.trace.get(self.trace_id)
                
                if trace:
                    # Save trace data to JSON file
                    trace_file_path = output_dir / "langfuse_trace.json"
                    with open(trace_file_path, "w", encoding="utf-8") as f:
                        json.dump(
                            trace.dict() if hasattr(trace, "dict") else trace,
                            f,
                            indent=2,
                            ensure_ascii=False,
                            default=str,
                        )
                    logger.info(f"[Langfuse] ✅ Trace saved successfully to: {trace_file_path}")
                    logger.info(f"[Langfuse] View at: {os.environ.get('LANGFUSE_HOST', 'http://localhost:3001')}/trace/{self.trace_id}")
                    trace_saved = True
                    break
                    
            except Exception as e:
                error_msg = str(e).lower()
                error_type = type(e).__name__
                
                # Check if it's a NotFoundError or similar
                if ("notfounderror" in error_type.lower() or "not found" in error_msg):
                    if attempt < max_retries - 1:
                        logger.info(f"[Langfuse] Trace not yet available, waiting {retry_delay} seconds before retry...")
                        time.sleep(retry_delay)
                        continue
                    else:
                        logger.warning(f"[Langfuse] Trace not found after {max_retries} attempts")
                else:
                    logger.warning(f"[Langfuse] Error retrieving trace: {e}")
                
                # On final attempt, save error details
                if attempt == max_retries - 1:
                    error_file_path = output_dir / "langfuse_trace_error.txt"
                    with open(error_file_path, "w", encoding="utf-8") as f:
                        f.write(f"Trace ID: {self.trace_id}\n")
                        f.write(f"Max retries attempted: {max_retries}\n")
                        f.write(f"Final error type: {error_type}\n")
                        f.write(f"Final error message: {str(e)}\n")
                        f.write(f"Timestamp: {datetime.now().isoformat()}\n")
                        f.write(f"Possible cause: Trace not yet propagated to Langfuse backend\n")
                        f.write(f"Recommendation: Check trace manually at {os.environ.get('LANGFUSE_HOST', 'http://localhost:3001')}/trace/{self.trace_id}\n")
                    logger.warning(f"[Langfuse] Error details saved to: {error_file_path}")
                    break
        
        if not trace_saved and not self.trace_id:
            # No trace ID was generated
            no_trace_file_path = output_dir / "no_trace_info.txt"
            with open(no_trace_file_path, "w", encoding="utf-8") as f:
                f.write("No trace ID was generated during execution.\n")
                f.write("Possible reasons:\n")
                f.write("1. Langfuse span creation failed\n")
                f.write("2. Environment variables not properly set\n")
                f.write("3. Langfuse service unavailable\n")
                f.write(f"Timestamp: {datetime.now().isoformat()}\n")
            logger.warning(f"[Langfuse] No trace info saved to: {no_trace_file_path}")


def main(argv: list[str] | None = None):
    """Main entry point for the orchestrator."""
    parser = argparse.ArgumentParser(
        description="Recruitment Orchestrator - Coordinates Crews for recruitment"
    )
    parser.add_argument(
        "test_case",
        type=str,
        help="Test case name (e.g., 'case_fullstack_001')"
    )
    
    args = parser.parse_args(argv)
    
    logger.info(f"Starting Recruitment Workflow for: {args.test_case}")
    
    orchestrator = RecruitmentOrchestrator(args.test_case)
    orchestrator.run()
    
    logger.info("Recruitment Workflow Completed Successfully!")


if __name__ == '__main__':
    main()
