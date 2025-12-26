"""Test Case Loader for Book Writing Workflow

Loads test cases from JSON files in the test_cases directory.
"""

import json
from pathlib import Path
from typing import Tuple


def get_test_case(test_case_name: str) -> dict:
    """Load a test case by name.
    
    Args:
        test_case_name: Name of the test case (without .json extension)
    
    Returns:
        Dictionary containing test case data with keys:
        - id: Test case identifier
        - title: Book title
        - topic: Book topic description
        - goal: Book goal and target audience
    
    Raises:
        FileNotFoundError: If test case file doesn't exist
        ValueError: If test case is missing required fields
    """
    # Get test cases directory
    test_cases_dir = Path(__file__).parent
    
    # Add .json extension if not present
    if not test_case_name.endswith('.json'):
        test_case_name += '.json'
    
    test_case_path = test_cases_dir / test_case_name
    
    if not test_case_path.exists():
        raise FileNotFoundError(f"Test case not found: {test_case_path}")
    
    # Load test case
    with open(test_case_path, 'r', encoding='utf-8') as f:
        test_case = json.load(f)
    
    # Validate required fields
    required_fields = ['topic', 'goal', 'title']
    missing_fields = [field for field in required_fields if field not in test_case]
    
    if missing_fields:
        raise ValueError(f"Test case missing required fields: {', '.join(missing_fields)}")
    
    return test_case


def list_test_cases() -> list[str]:
    """List all available test cases.
    
    Returns:
        List of test case names (without .json extension)
    """
    test_cases_dir = Path(__file__).parent
    test_cases = []
    
    for file_path in test_cases_dir.glob('*.json'):
        test_cases.append(file_path.stem)
    
    return sorted(test_cases)


if __name__ == '__main__':
    # Demo: List and load test cases
    print("Available test cases:")
    for tc_name in list_test_cases():
        print(f"  - {tc_name}")
    
    print("\nLoading first test case...")
    if test_cases := list_test_cases():
        tc = get_test_case(test_cases[0])
        print(f"Title: {tc['title']}")
        print(f"Topic: {tc['topic'][:100]}...")
