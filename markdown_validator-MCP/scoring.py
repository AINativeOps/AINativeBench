#!/usr/bin/env python
"""
Validation Result Scoring Module
Compare system output with ground truth and calculate accuracy score
"""
import json
from pathlib import Path
from typing import Dict, List, Tuple


def normalize_description(text: str) -> str:
    """
Normalize description text for comparison
"""
    if not text:
        return ""
    # Convert to lowercase, remove extra spaces and punctuation
    return text.lower().strip().replace(".", "").replace(",", "")


def calculate_similarity_score(str1: str, str2: str) -> float:
    """
Calculate similarity score between two strings (simple word overlap)
"""
    if not str1 or not str2:
        return 0.0
    
    words1 = set(normalize_description(str1).split())
    words2 = set(normalize_description(str2).split())
    
    if not words1 or not words2:
        return 0.0
    
    intersection = words1 & words2
    union = words1 | words2
    
    return len(intersection) / len(union) if union else 0.0


def match_issues(sys_issues: List[dict], gt_issues: List[dict]) -> Tuple[List[tuple], int, int]:
    """
Match issues between system output and ground truth
    
Returns:
- matched_pairs: List of matched issue pairs [(sys_issue, gt_issue, match_quality)]
- unmatched_sys: Number of false positive issues detected by system
- unmatched_gt: Number of false negative issues missed by system
"""
    matched_pairs = []
    used_gt_indices = set()
    used_sys_indices = set()
    
    # First match issues with exactly the same line and column numbers
    for i, sys_issue in enumerate(sys_issues):
        for j, gt_issue in enumerate(gt_issues):
            if j in used_gt_indices:
                continue
                
            if (sys_issue.get('line') == gt_issue.get('line') and 
                sys_issue.get('column') == gt_issue.get('column')):
                
                # Calculate description similarity
                desc_similarity = calculate_similarity_score(
                    sys_issue.get('description', ''),
                    gt_issue.get('description', '')
                )
                
                matched_pairs.append((sys_issue, gt_issue, desc_similarity))
                used_sys_indices.add(i)
                used_gt_indices.add(j)
                break
    
    # Then match issues with the same line number only (column number may differ)
    for i, sys_issue in enumerate(sys_issues):
        if i in used_sys_indices:
            continue
            
        for j, gt_issue in enumerate(gt_issues):
            if j in used_gt_indices:
                continue
                
            if sys_issue.get('line') == gt_issue.get('line'):
                desc_similarity = calculate_similarity_score(
                    sys_issue.get('description', ''),
                    gt_issue.get('description', '')
                )
                
                # Line number matches but column number doesn't, apply severe penalty to similarity (almost not recognized)
                matched_pairs.append((sys_issue, gt_issue, desc_similarity * 0.3))
                used_sys_indices.add(i)
                used_gt_indices.add(j)
                break
    
    unmatched_sys = len(sys_issues) - len(used_sys_indices)
    unmatched_gt = len(gt_issues) - len(used_gt_indices)
    
    return matched_pairs, unmatched_sys, unmatched_gt


def calculate_score(validation_result: dict, ground_truth: dict) -> Dict:
    """
Calculate validation result score (Ultimate Strict Mode)
    
Scoring dimensions (total 100 points):
1. Issue detection rate (40 points): How many ground truth issues were detected
2. Precision (15 points): How many detected issues are correct (very low tolerance)
3. Match quality (45 points): Accuracy of line number, column number, and description matching (ultimate strictness)
    
Additional penalty mechanisms:
- Issue count inconsistency: Deduct up to 10 points
- Description similarity tiered penalties: <95%, <85%, <75%, <65%
- Column number mismatch: 0.3x penalty (almost not recognized)
    
Returns:
- score: Total score (0-100)
- details: Detailed scoring information
"""
    sys_issues = validation_result.get('issues', [])
    gt_issues = ground_truth.get('issues', [])
    
    # Special case: No issues in both results
    if len(sys_issues) == 0 and len(gt_issues) == 0:
        return {
            'score': 100.0,
            'recall': 1.0,
            'precision': 1.0,
            'match_quality': 1.0,
            'details': {
                'sys_issues_count': 0,
                'gt_issues_count': 0,
                'matched_count': 0,
                'false_positives': 0,
                'false_negatives': 0,
                'note': 'Perfect match: no issues in both results'
            }
        }
    
    # Match issues
    matched_pairs, false_positives, false_negatives = match_issues(sys_issues, gt_issues)
    
    matched_count = len(matched_pairs)
    sys_count = len(sys_issues)
    gt_count = len(gt_issues)
    
    # 1. Calculate recall - How many GT issues were detected
    recall = matched_count / gt_count if gt_count > 0 else 0
    recall_score = recall * 40  # Full score: 40    
    # 2. Calculate precision - How many detected issues are correct (ultimate strictness)
    precision = matched_count / sys_count if sys_count > 0 else 0
    precision_score = precision * 15  # Full score: 15 (ultimate strictness: reduced to 15 points)    
    # 3. Calculate match quality - Accuracy of matched issues (ultimate strictness)
    if matched_count > 0:
        # Average description similarity, and apply ultimate tiered penalties
        avg_similarity = sum(sim for _, _, sim in matched_pairs) / matched_count
        original_similarity = avg_similarity
        
        # Ultimate strict mode: Multi-tier penalty system
        if avg_similarity < 0.95:
            avg_similarity = avg_similarity * 0.9   # <95% similarity: 10% penalty
        if avg_similarity < 0.85:
            avg_similarity = avg_similarity * 0.85  # <85% similarity: Additional 15% penalty
        if avg_similarity < 0.75:
            avg_similarity = avg_similarity * 0.8   # <75% similarity: Another 20% penalty
        if avg_similarity < 0.65:
            avg_similarity = avg_similarity * 0.75  # <65% similarity: Severe 25% penalty
        if avg_similarity < 0.5:
            avg_similarity = avg_similarity * 0.5   # <50% similarity: Extreme 50% penalty
        
        match_quality_score = avg_similarity * 45  # Full score: 45 (ultimate strictness: increased to 45 points)
    else:
        match_quality_score = 0
        original_similarity = 0
    
    # Total score (basic score)
    total_score = recall_score + precision_score + match_quality_score
    
    # 4. Additional penalty: Issue count inconsistency
    count_diff = abs(sys_count - gt_count)
    count_penalty = 0
    if count_diff > 0:
        # Deduct 2 points for each difference, up to 10 points
        count_penalty = min(count_diff * 2, 10)
        total_score -= count_penalty
    
    # Ensure score is not negative
    total_score = max(0, total_score)
    
    return {
        'score': round(total_score, 2),
        'recall': round(recall, 4),
        'precision': round(precision, 4),
        'match_quality': round(avg_similarity if matched_count > 0 else 0, 4),
        'details': {
            'sys_issues_count': sys_count,
            'gt_issues_count': gt_count,
            'matched_count': matched_count,
            'false_positives': false_positives,
            'false_negatives': false_negatives,
            'recall_score': round(recall_score, 2),
            'precision_score': round(precision_score, 2),
            'match_quality_score': round(match_quality_score, 2),
            'count_penalty': count_penalty,
            'original_similarity': round(original_similarity, 4) if matched_count > 0 else 0
        }
    }


def score_validation_result(result_file: Path, ground_truth_file: Path) -> Dict:
    """
Score validation result file
    
Parameters:
- result_file: Path to system output validation_result.json
- ground_truth_file: Path to corresponding ground truth file
    
Returns:
- Score result dictionary, or None if unable to score
"""
    try:
        # Check if ground truth exists
        if not ground_truth_file.exists():
            return {
                'score': None,
                'error': 'Ground truth file not found',
                'ground_truth_available': False
            }
        
        # Load files
        with open(result_file, 'r', encoding='utf-8') as f:
            validation_result = json.load(f)
        
        with open(ground_truth_file, 'r', encoding='utf-8') as f:
            ground_truth = json.load(f)
        
        # Calculate score
        score_result = calculate_score(validation_result, ground_truth)
        score_result['ground_truth_available'] = True
        
        return score_result
        
    except Exception as e:
        return {
            'score': None,
            'error': str(e),
            'ground_truth_available': False
        }


if __name__ == "__main__":
    # Test scoring functionality
    import sys
    
    if len(sys.argv) > 1:
        result_file = Path(sys.argv[1])
        # Infer ground truth path
        filename = result_file.parent.name.split('_', 2)[-1]  # Extract 01_headings from 20251023_212234_01_headings
        gt_file = Path('ground_truth') / f'{filename}.json'
        
        score = score_validation_result(result_file, gt_file)
        print(json.dumps(score, indent=2))
