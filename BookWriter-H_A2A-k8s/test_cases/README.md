# BookWriter-H_A2A

This directory contains test cases for evaluating the book generation system. Each test case represents a story generation scenario across various genres and narrative styles.

## Test Case Format

All test cases are stored as JSON files following a standardized schema with four required fields.

### Schema Structure

```json
{
    "id": "string",
    "title": "string",
    "topic": "string",
    "goal": "string"
}
```

## Field Specifications

### id
- **Type**: String
- **Required**: Yes
- **Purpose**: Uniquely identifies each test case
- **Format**: Alphanumeric identifier with prefix "tc" followed by zero-padded sequential number
- **Content**: Test case identifier (e.g., "tc001", "tc050", "tc100")

### title
- **Type**: String
- **Required**: Yes
- **Purpose**: Specifies the proposed title for the generated story
- **Content**: Creative title that captures the essence of the narrative
- **Format**: Free-form text representing the story title

### topic
- **Type**: String
- **Required**: Yes
- **Purpose**: Defines the genre and thematic classification of the story
- **Content**: Genre designation, which may include:
  - Single genre (e.g., "Metaphysical Fantasy")
  - Multiple genres separated by commas (e.g., "Science Fiction, Political Thriller")
  - Subgenre specifications (e.g., "Horror, Psychological Horror")
- **Format**: Comma-separated list of genre categories

### goal
- **Type**: String
- **Required**: Yes
- **Purpose**: Provides comprehensive instructions for story generation
- **Content**: Detailed narrative requirements and creative directives, typically including:
  - Core narrative premise and protagonist information
  - Thematic focus areas and elements to emphasize
  - Specific scenes or moments to include
  - Stylistic requirements and tone specifications
  - Character development expectations
  - Plot structure guidance
  - Thematic exploration requirements
  - Target audience considerations
- **Format**: Extended prose description of generation objectives

## Data Source and Collection

The test cases in this directory are derived from the **Reasoning-Engaging-Story Dataset** available on Hugging Face. The dataset collection process:

- **Source Dataset**: [rekrek/reasoning-engaging-story](https://huggingface.co/datasets/rekrek/reasoning-engaging-story) - a curated collection of story prompts and narrative scenarios
- **Sampling Method**: Selection of 100 entries from the source dataset
- **Data Transformation**: Selected entries were extracted and reformatted to conform to the standardized four-field schema described above
- **Field Mapping**: Original dataset fields were consolidated and restructured into `id`, `title`, `topic`, and `goal`
- **Manual Adaptation**: Format adjustments and field standardization were performed manually to ensure compatibility with the book generation system

This methodology ensures diversity in narrative genres, thematic approaches, and complexity levels while maintaining consistent structure for systematic evaluation.

## File Organization

Test case files follow a numerical naming convention:

- **Pattern**: `{number}.json`
- **Range**: 001 to 100
- **Example**: `001.json`, `050.json`, `100.json`

Each filename consists of a zero-padded three-digit sequence number, facilitating ordered processing and identification.

## Execution Trace

When the system executes correctly, detailed execution traces are generated showing agent workflows, tool usage, task completion metrics, and the generated book content.

### Example Trace Visualization

![Execution Trace Demo](trace_demo.png)

The trace visualization provides a comprehensive view of the book generation workflow, including agent interactions, task execution flow, and performance metrics.
