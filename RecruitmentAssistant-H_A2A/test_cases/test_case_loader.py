"""Test Case Loader for Intelligent Recruitment Platform

Provides utilities to load, validate, and manage test cases for the recruitment workflow.
Each test case consists of:
- job.json: Job description and requirements
- candidates.json: Pool of candidate profiles
"""

import json
from pathlib import Path
from typing import Dict, List, Optional, Any
from datetime import datetime


class TestCaseLoader:
    """Loader for recruitment test cases."""
    
    def __init__(self, test_cases_dir: Optional[Path] = None):
        """Initialize the test case loader.
        
        Args:
            test_cases_dir: Path to test cases directory (default: current file's parent)
        """
        if test_cases_dir is None:
            test_cases_dir = Path(__file__).parent
        self.test_cases_dir = Path(test_cases_dir)
    
    def list_test_cases(self) -> List[str]:
        """List all available test cases.
        
        Returns:
            List of test case names (directory names starting with 'case_')
        """
        test_cases = []
        for item in self.test_cases_dir.iterdir():
            if item.is_dir() and item.name.startswith("case_"):
                # Verify it has required files
                if self._validate_test_case_structure(item):
                    test_cases.append(item.name)
        return sorted(test_cases)
    
    def _validate_test_case_structure(self, case_dir: Path) -> bool:
        """Validate that a test case has required files.
        
        Args:
            case_dir: Path to test case directory
        
        Returns:
            True if structure is valid
        """
        job_file = case_dir / "job.json"
        candidates_file = case_dir / "candidates.json"
        return job_file.exists() and candidates_file.exists()
    
    def load_test_case(self, case_name: str, include_current_year: bool = True) -> Dict[str, Any]:
        """Load a test case by name.
        
        Args:
            case_name: Name of the test case (e.g., 'case_fullstack_001')
            include_current_year: Whether to add current_year field
        
        Returns:
            Dictionary containing combined job and candidates data
        
        Raises:
            FileNotFoundError: If test case or required files not found
            json.JSONDecodeError: If JSON files are invalid
        """
        case_path = self.test_cases_dir / case_name
        
        if not case_path.exists():
            raise FileNotFoundError(
                f"Test case '{case_name}' not found in {self.test_cases_dir}"
            )
        
        job_file = case_path / "job.json"
        candidates_file = case_path / "candidates.json"
        
        if not job_file.exists():
            raise FileNotFoundError(f"Job file not found: {job_file}")
        if not candidates_file.exists():
            raise FileNotFoundError(f"Candidates file not found: {candidates_file}")
        
        # Load job data
        with open(job_file, "r", encoding="utf-8") as f:
            job_data = json.load(f)
        
        # Load candidates data
        with open(candidates_file, "r", encoding="utf-8") as f:
            candidates_data = json.load(f)
        
        # Combine data
        if include_current_year:
            job_data["current_year"] = str(datetime.now().year)
        
        job_data["candidates_pool"] = candidates_data.get("candidates", [])
        
        return job_data
    
    def get_test_case_info(self, case_name: str) -> Dict[str, Any]:
        """Get summary information about a test case.
        
        Args:
            case_name: Name of the test case
        
        Returns:
            Dictionary with test case metadata
        """
        try:
            data = self.load_test_case(case_name, include_current_year=False)
            return {
                "case_name": case_name,
                "job_title": data.get("job_title", "Unknown"),
                "company_name": data.get("company_name", "Unknown"),
                "industry": data.get("industry", "Unknown"),
                "experience_level": data.get("experience_level", "Unknown"),
                "candidates_count": len(data.get("candidates_pool", [])),
                "has_technical_requirements": bool(data.get("technical_requirements")),
                "has_experience_requirements": bool(data.get("experience_requirements")),
            }
        except Exception as e:
            return {
                "case_name": case_name,
                "error": str(e)
            }
    
    def validate_test_case(self, case_name: str) -> tuple[bool, Optional[str]]:
        """Validate a test case structure and content.
        
        Args:
            case_name: Name of the test case
        
        Returns:
            Tuple of (is_valid, error_message)
        """
        try:
            case_path = self.test_cases_dir / case_name
            
            if not case_path.exists():
                return False, f"Test case directory not found: {case_path}"
            
            if not case_path.is_dir():
                return False, f"Test case path is not a directory: {case_path}"
            
            # Check required files
            job_file = case_path / "job.json"
            candidates_file = case_path / "candidates.json"
            
            if not job_file.exists():
                return False, f"Missing job.json in {case_name}"
            
            if not candidates_file.exists():
                return False, f"Missing candidates.json in {case_name}"
            
            # Validate JSON structure
            with open(job_file, "r", encoding="utf-8") as f:
                job_data = json.load(f)
                
            required_job_fields = ["job_title", "company_name"]
            missing_fields = [f for f in required_job_fields if f not in job_data]
            if missing_fields:
                return False, f"Missing required fields in job.json: {', '.join(missing_fields)}"
            
            with open(candidates_file, "r", encoding="utf-8") as f:
                candidates_data = json.load(f)
            
            if "candidates" not in candidates_data:
                return False, "Missing 'candidates' key in candidates.json"
            
            if not isinstance(candidates_data["candidates"], list):
                return False, "'candidates' must be a list"
            
            if len(candidates_data["candidates"]) == 0:
                return False, "No candidates found in candidates.json"
            
            return True, None
            
        except json.JSONDecodeError as e:
            return False, f"Invalid JSON format: {e}"
        except Exception as e:
            return False, f"Validation error: {e}"


# Convenience functions for quick access

def load_test_case(case_name: str, test_cases_dir: Optional[Path] = None) -> Dict[str, Any]:
    """Load a test case (convenience function).
    
    Args:
        case_name: Name of the test case
        test_cases_dir: Optional path to test cases directory
    
    Returns:
        Combined job and candidates data
    """
    loader = TestCaseLoader(test_cases_dir)
    return loader.load_test_case(case_name)


def list_test_cases(test_cases_dir: Optional[Path] = None) -> List[str]:
    """List all test cases (convenience function).
    
    Args:
        test_cases_dir: Optional path to test cases directory
    
    Returns:
        List of test case names
    """
    loader = TestCaseLoader(test_cases_dir)
    return loader.list_test_cases()


def get_test_case_info(case_name: str, test_cases_dir: Optional[Path] = None) -> Dict[str, Any]:
    """Get test case info (convenience function).
    
    Args:
        case_name: Name of the test case
        test_cases_dir: Optional path to test cases directory
    
    Returns:
        Test case metadata
    """
    loader = TestCaseLoader(test_cases_dir)
    return loader.get_test_case_info(case_name)


def validate_test_case(case_name: str, test_cases_dir: Optional[Path] = None) -> tuple[bool, Optional[str]]:
    """Validate a test case (convenience function).
    
    Args:
        case_name: Name of the test case
        test_cases_dir: Optional path to test cases directory
    
    Returns:
        Tuple of (is_valid, error_message)
    """
    loader = TestCaseLoader(test_cases_dir)
    return loader.validate_test_case(case_name)


# CLI for testing
if __name__ == "__main__":
    import sys
    
    loader = TestCaseLoader()
    
    print("Available Test Cases:")
    print("=" * 60)
    
    cases = loader.list_test_cases()
    if not cases:
        print("No test cases found!")
        sys.exit(1)
    
    for case in cases:
        info = loader.get_test_case_info(case)
        is_valid, error = loader.validate_test_case(case)
        
        status = "✅" if is_valid else "❌"
        print(f"\n{status} {case}")
        
        if is_valid:
            print(f"   Position: {info['job_title']}")
            print(f"   Company: {info['company_name']}")
            print(f"   Industry: {info['industry']}")
            print(f"   Candidates: {info['candidates_count']}")
        else:
            print(f"   Error: {error}")
    
    print("\n" + "=" * 60)
    print(f"Total: {len(cases)} test case(s)")
