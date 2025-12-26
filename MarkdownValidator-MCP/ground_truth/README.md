# MarkdownValidator-MCP

This directory contains expected validation results (ground truth) for all test cases to verify system accuracy.

## Folder Structure

Each test case has a matching JSON file in `ground_truth/`:
```
test_cases/01_headings.md           → ground_truth/01_headings.json
test_cases/02_horizontal_rules.md   → ground_truth/02_horizontal_rules.json
...
```

## JSON Format

Each ground truth file contains:

```json
{
  "issues": [
    {
      "line": <line_number>,
      "column": <column_number>,
      "description": "Issue description",
      "severity": "error",
      "rule_id": "Rule ID (e.g., MD022)",
      "rule_name": "Rule name"
    }
  ],
  "summary": "Overall summary"
}
```

### Field Details

- **issues**: list of issues  
  - `line`: line number  
  - `column`: column number  
  - `description`: issue description  
  - `severity`: usually `"error"`  
  - `rule_id`: PyMarkdown rule ID (e.g., MD022, MD041)  
  - `rule_name`: full rule name  

- **summary**: summary of issues  
  - No issues: `"No markdown validation issues found."`  
  - Single issue: `"Found 1 issue: [rule name] violation."`  
  - Multiple issues: `"Found N issues: X rule1, Y rule2."`  

## How It Is Generated

Ground truth files are produced by `generate_ground_truth.py`:
```bash
uv run python generate_ground_truth.py
```
The script uses PyMarkdownApi to scan test files directly for accurate ground truth.

## Statistics

- **Total files**: 60  
- **Coverage**:  
  - Basic Markdown syntax (headings, lists, code blocks, etc.)  
  - Complex nested structures  
  - Comprehensive cases  
  - Real-world document samples  

## Usage

1. **Unit tests**: compare system output with ground truth.  
2. **Quality evaluation**: compute accuracy, recall, and related metrics.  
3. **Regression testing**: ensure code updates don’t break existing behavior.  
4. **CI pipelines**: automated verification.  

## Notes

- Ground truth is based on PyMarkdown’s default rule configuration.  
- Some complex nested structures may expose PyMarkdown bugs (handled during generation).  
- If test cases change, regenerate the corresponding ground truth.  

## Update Process

1. Modify or add test files in `test_cases/`.  
2. Run the generator: `uv run python generate_ground_truth.py`.  
3. Validate the newly generated ground truth files.  
4. Commit the updates.  

## Related Files

- `../test_cases/`: source test cases  
- `../generate_ground_truth.py`: ground truth generator  
- `../test.py`: batch test runner  
