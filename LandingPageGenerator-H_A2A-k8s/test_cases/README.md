# LandingPageGenerator-H_A2A

This directory contains test cases for evaluating the AI-driven landing page generation system. Each test case represents a product or service specification from diverse business domains across various industries.

## Test Case Format

All test cases are stored as JSON files following a standardized schema with five required fields.

### Schema Structure

```json
{
    "name": "string",
    "description": "string",
    "category": "string",
    "idea": "string",
    "key_features": ["string", "string", "..."]
}
```

## Field Specifications

### name

**Type**: String  
**Required**: Yes  
**Purpose**: Serves as unique identifier for test case execution and output file naming  
**Format**: snake_case convention (lowercase with underscores)  
**Content**: Concise product/service identifier that reflects the primary offering

### description

**Type**: String  
**Required**: Yes  
**Purpose**: Provides single-line summary used for HTML meta descriptions and hero section display  
**Content**: Concise product/service description typically including:
- Primary value proposition
- Core functionality or offering
- Target use case or benefit
- Technical specifications when applicable

**Constraints**: Maximum 100 characters to ensure compatibility with SEO meta description length limits

### category

**Type**: String  
**Required**: Yes  
**Purpose**: Enables domain-specific template selection and content generation strategies  
**Format**: snake_case convention  
**Content**: Business domain classification from predefined enumeration:
- `saas_productivity`: Software-as-a-Service and productivity tools
- `marketing_agency`: Marketing services and agency offerings
- `ecommerce_fashion`: E-commerce and fashion retail
- `health_fitness`: Health, wellness, and fitness products/services
- `smart_home`: Smart home devices and IoT products
- `local_service`: Local business and service providers
- `developer_tools`: Development tools and platforms
- `education_tech`: Educational technology and learning platforms
- `travel_mobility`: Travel, transportation, and mobility services
- `food_beauty`: Food products and beauty/cosmetics
- `electronics`: Consumer electronics and hardware devices
- `creative_tools`: Creative software and design tools

### idea

**Type**: String  
**Required**: Yes  
**Purpose**: Core natural language input that drives autonomous content generation for landing page sections  
**Content**: Structured narrative describing the product/service offering, formatted as 3-5 sentences containing:

1. **Problem Statement or Context**: Identifies the user need or use case
2. **Solution Capabilities**: Describes how the product/service addresses the need
3. **Expected Outcomes**: Articulates verifiable benefits or results

**Constraints**: 
- Word count: 100-200 words
- Must contain only factual, verifiable claims
- Avoids marketing hyperbole or unsubstantiated superlatives
- Uses neutral, descriptive language suitable for multi-template adaptation

### key_features

**Type**: Array of Strings  
**Required**: Yes  
**Purpose**: Defines feature list rendered in landing page feature sections, ordered by priority  
**Format**: Each array element represents one feature specification  
**Content**: 6-8 feature items, each consisting of 3-6 words describing:
- Technical capabilities
- Functional attributes
- User-facing benefits
- Integration capabilities
- Performance characteristics

**Constraints**:
- Array length: 6-8 items
- Item length: 3-6 words per feature
- Features ordered by priority (highest priority first)

## Data Source and Collection

The test cases in this directory are synthetically generated using a multi-source reference methodology designed to ensure domain diversity and real-world applicability while maintaining compliance with open data licensing.

### Source Datasets

Test case development references multiple public datasets for domain terminology, structural patterns, and factual anchoring:

| Domain | Dataset | License | Reference Purpose |
|--------|---------|---------|-------------------|
| E-commerce Products | Amazon Reviews 2023 | [Dataset Terms](https://huggingface.co/datasets/McAuley-Lab/Amazon-Reviews-2023) | Product category taxonomy, metadata schema patterns, feature terminology |
| Mobile Applications | Google Play Store Apps | [Kaggle Terms](https://www.kaggle.com/datasets/lava18/google-play-store-apps) | App categorization schema, feature description patterns |
| SaaS Products | Product Hunt Dataset | [Kaggle Terms](https://www.kaggle.com/datasets/jashjasani/producthunt2023) | Product positioning terminology, value proposition patterns |
| Food/Beauty Products | Open Food Facts | ODbL (Attribution + ShareAlike) | Ingredient vocabulary, product attribute terminology |
| Smart Home | Home Assistant Docs | Apache-2.0 | IoT integration terminology, device capability descriptions |
| Local Services | Yelp Open Dataset | [Dataset Terms](https://www.kaggle.com/datasets/yelp-dataset/yelp-dataset) | Service attribute patterns, business category taxonomy |
| Geospatial | OpenStreetMap | ODbL (Attribution required) | Location-based service terminology, POI categorization |
| Transit | GTFS Specification | [Google Terms](https://developers.google.com/transit/gtfs/) | Transportation terminology, mobility service patterns |

### Collection Methodology

1. **Domain Selection**: Product/service domains selected to maximize cross-industry coverage and template diversity
2. **Schema Extraction**: Referenced datasets analyzed for field naming conventions, category taxonomies, and structural patterns
3. **Terminology Mining**: Domain-specific vocabulary extracted from dataset metadata and documentation
4. **Synthetic Generation**: Test cases authored as original compositions using domain terminology while ensuring:
   - All `description` and `idea` fields are original neutral reformulations, not copied text
   - Factual accuracy and verifiable claims only
   - Compliance with source dataset licensing terms
   - No personally identifiable information included
5. **Schema Validation**: Each test case validated against the five-field schema and constraint requirements

This methodology ensures systematic coverage across business domains while maintaining full compliance with data licensing requirements and enabling reproducible evaluation of the landing page generation system.

## File Organization

Test case files follow a sequential numerical naming convention for systematic organization and execution:

**Pattern**: `{number}_{product_identifier}.json`  
**Numbering**: Three-digit zero-padded sequence (001-999)  
**Identifier**: snake_case product/service name matching the `name` field value

**Examples**:
- `001_wireless_earbuds_pro.json`
- `017_ai_writing_copilot.json`
- `028_creator_portfolio_one.json`

The filename structure enables:
- Sequential test execution and batch processing
- Easy identification and reference in execution logs
- Alphabetical sorting aligned with logical test sequence
- Direct mapping between filename and test case `name` field

## Execution Trace

When the system executes correctly, detailed execution traces are generated showing multi-agent workflows, tool invocations, and task completion metrics. The trace includes:

- **Crew Creation Events**: Initialization of autonomous agent crews
- **Task Execution**: Individual agent tasks with creation and completion timestamps
- **Tool Usage**: Invocations of specialized tools (e.g., web search, file operations, content generation)
- **Completion Metrics**: Token counts, execution duration, and task status indicators

These traces enable systematic evaluation of:
- Agent collaboration patterns
- Tool selection strategies
- Execution efficiency metrics
- Error recovery behaviors

Execution traces are stored in the `test_results/` directory alongside generated landing page artifacts.

### Example Trace

![Execution Trace Demo](trace_demo.png)

*Figure: Sample execution trace showing crew initialization, agent task execution, tool invocations, and completion metrics with timestamps.*
