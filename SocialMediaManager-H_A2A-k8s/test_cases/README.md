# SocialMediaManager-H_A2A

This directory contains test cases for evaluating the Shakespeare-style X post generation system with self-evaluation loop. Each test case represents a technology-related topic that serves as input for the multi-agent content generation workflow.

## Test Case Format

All test cases are stored as JSON files following a standardized schema with two required fields.

### Schema Structure

```json
{
    "topic": "string",
    "description": "string"
}
```

## Field Specifications

### topic

- **Type**: String
- **Required**: Yes
- **Purpose**: Specifies the subject matter for content generation
- **Format**: Comma-separated keywords or categories representing the main themes
- **Content**: Technical domains, technology trends, or topical subjects (e.g., "Web Development, AI Trends", "Cryptography, Security")
- **Usage**: Serves as the primary input to the Topic Analyzer agent for extracting key insights and creative angles

### description

- **Type**: String
- **Required**: Yes
- **Purpose**: Provides contextual information about the topic
- **Content**: A brief narrative, headline, or explanatory text that adds depth to the topic keywords
- **Format**: Free-form text, typically ranging from a single sentence to a short paragraph
- **Usage**: Offers additional context to guide content generation and thematic interpretation

## Data Source and Collection

The test cases in this directory are derived from the **Tech Keywords Topics Summary Dataset** available on Hugging Face. The dataset collection process:

- **Source Dataset**: [ilsilfverskiold/tech-keywords-topics-summary](https://huggingface.co/datasets/ilsilfverskiold/tech-keywords-topics-summary) - a curated collection of technology-related topics with keyword classifications
- **Sampling Method**: Random selection of 100 entries from the source dataset
- **Data Transformation**: Selected entries were reformatted to conform to the standardized two-field schema described above
- **Field Mapping**: 
  - Original topic keywords were mapped to the `topic` field
  - Original summary or description text was mapped to the `description` field
- **Coverage**: The selected samples span diverse technology domains including artificial intelligence, web development, systems programming, cybersecurity, blockchain, software engineering practices, and emerging technology trends

This methodology ensures diversity in technical topics while maintaining consistent structure for systematic evaluation of the content generation system.

## File Organization

Test case files follow a numerical naming convention:

- **Pattern**: `{number}.json`
- **Range**: 001 to 100
- **Example**: `001.json`, `050.json`, `100.json`

Each filename consists of a zero-padded three-digit sequence number for systematic ordering and identification.

## Usage in System Workflow

Test cases serve as inputs to the orchestrated multi-agent workflow:

1. **Topic Analysis Phase**: The `topic` and `description` fields are processed by the Topic Analyzer agent to extract key themes, complexity assessment, and creative angles
2. **Content Generation Phase**: Analyzed insights guide the Content Generator agent in creating Shakespeare-style X posts
3. **Evaluation Phase**: Generated content is validated against quality criteria by the Post Reviewer agent
4. **Iterative Refinement**: Failed validations trigger regeneration with feedback until quality standards are met or maximum retries are reached

## Output Correspondence

When the system executes successfully, each test case generates corresponding output in `test_results/run_<timestamp>/`:

- **x_post.md**: Final validated Shakespeare-style post (200-280 characters)
- **metadata.json**: Execution metadata including retry count, validation status, and duration
- **langfuse_trace.json**: Complete execution trace with agent interactions and tool usage (if tracing is enabled)

The structured test case format enables reproducible evaluation of the system's content generation quality, agent coordination effectiveness, and self-evaluation loop convergence across diverse technical topics.

## Execution Trace

![Execution Trace Demo](trace_demo.png)
