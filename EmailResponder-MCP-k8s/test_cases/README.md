# EmailResponder-MCP

This directory contains test cases for evaluating the email auto-responder system. Each test case represents an email scenario that the system processes to generate appropriate automated responses.

## Test Case Format

All test cases are stored as JSON files following a standardized schema with six required fields.

### Schema Structure

```json
{
    "id": "string",
    "threadId": "string",
    "sender": "string",
    "subject": "string",
    "date": "string",
    "snippet": "string"
}
```

## Field Specifications

### id

- **Type**: String
- **Required**: Yes
- **Purpose**: Uniquely identifies the email message
- **Format**: Alphanumeric identifier (e.g., `test_email_001`, `1923af89b2c4d5e6`)
- **Content**: A unique string that serves as the primary identifier for the email in the system

### threadId

- **Type**: String
- **Required**: Yes
- **Purpose**: Links related emails in a conversation thread
- **Format**: Alphanumeric identifier matching the email threading structure
- **Content**: Thread identifier that groups related messages together. For standalone emails, this typically matches the `id` field

### sender

- **Type**: String
- **Required**: Yes
- **Purpose**: Identifies the email originator
- **Format**: Valid email address format (e.g., `user@domain.com`, `"Name" <user@domain.com>`)
- **Content**: The sender's email address, optionally including display name in standard email format

### subject

- **Type**: String
- **Required**: Yes
- **Purpose**: Provides the email subject line for context and classification
- **Content**: The email subject text as it appears in the message header. May include common patterns such as:
  - Direct requests or questions
  - Meeting invitations
  - Project updates
  - Business inquiries
  - Professional correspondence topics

### date

- **Type**: String
- **Required**: Yes
- **Purpose**: Records the email timestamp for temporal analysis and prioritization
- **Format**: `YYYY-MM-DD HH:MM:SS` (24-hour format)
- **Content**: The datetime when the email was sent or received, used for determining urgency and temporal context

### snippet

- **Type**: String
- **Required**: Yes
- **Purpose**: Contains the email body content for analysis and response generation
- **Content**: The full or preview text of the email message. This field is analyzed to:
  - Determine email intent and classification
  - Assess priority and urgency
  - Extract key information for response generation
  - Identify action items or requests

## Data Source and Collection

The test cases in this directory are derived from the **Phishing Email Dataset** available on Hugging Face:

- **Source Dataset**: [zefang-liu/phishing-email-dataset](https://huggingface.co/datasets/zefang-liu/phishing-email-dataset)
- **Sampling Method**: Random selection of 100 entries from the source dataset
- **Data Transformation**: Selected entries were reformatted to conform to the standardized six-field schema described above
- **Field Mapping**: 
  - Original email content fields were extracted and mapped to the `snippet` field
  - Email metadata (sender, subject, date) were preserved where available
  - Missing fields (`id`, `threadId`) were synthetically generated using consistent patterns
  - Date fields were normalized to the standard `YYYY-MM-DD HH:MM:SS` format

This methodology ensures diversity in email types, communication styles, and content scenarios while maintaining consistent structure for systematic evaluation of the auto-responder system.

## File Organization

Test case files follow a numerical naming convention:

- **Pattern**: `{NNN}.json` where NNN is a three-digit number with leading zeros
- **Range**: 001 to 100
- **Example**: `001.json`, `042.json`, `100.json`

The system uses zero-based indexing for email processing:
- `--email-index 0` loads `001.json`
- `--email-index 1` loads `002.json`
- `--email-index 99` loads `100.json`

## Execution Trace

When the system processes test cases in mock mode, it generates detailed execution traces in the `test_results/` directory. Each execution creates a timestamped session folder containing:

- `execution_log.json`: Processing metadata and timing information
- `inbox_email.json`: The analyzed email data with classification results
- `draft_email.json`: The generated response draft
- `langfuse_trace.json`: Detailed agent workflow and tool usage traces

These artifacts enable comprehensive evaluation of the system's performance across different email scenarios.

### Trace Visualization

![Execution Trace Demo](./trace_demo.png)
