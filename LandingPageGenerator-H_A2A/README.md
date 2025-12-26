# LandingPageGenerator-H_A2A

Multi-agent system for generating production-ready HTML landing pages from product ideas. Built with CrewAI and Model Context Protocol (MCP).

> **🚀 Now with A2A Server Architecture!** This project uses Agent-to-Agent (A2A) protocol with distributed microservices architecture. Each crew runs as an independent HTTP server with **self-contained services** (all crew files inside A2A server folders). See [A2A Architecture Guide](docs/A2A_ARCHITECTURE.md), [Quick Start](docs/QUICK_START_A2A.md), and [Crew Reorganization](docs/CREW_REORGANIZATION.md) for details.

## Overview

Automates landing page creation through:
- **Idea Expansion**: Analyze product ideas and create comprehensive briefs
- **Template Selection**: Choose the best HTML template for the product
- **Content Generation**: Generate complete HTML with real marketing content
- **Quality Validation**: Automated validation with scoring

## Project Structure

```
LandingPageGenerator-H_A2A/
├── src/
│   ├── orchestrator/
│   │   └── orchestrator.py          # Main execution engine
│   ├── crews/                       # Specialized AI agent crews
│   │   ├── idea_expansion/          # Idea analysis crew
│   │   ├── template_selection/      # Template selection crew
│   │   └── content_creation/        # Content generation crew
│   ├── tools/
│   │   ├── mcp_server.py           # MCP server (HTTP/SSE)
│   │   └── html_validator.py       # HTML validation and scoring
│   ├── shared/                      # Shared validation constants
│   └── templates/                   # Pre-built HTML templates
├── test_cases/                      # Test case definitions (JSON)
├── test_results/                    # Generated HTML and results
└── test.py                          # Batch test runner
```

## Architecture

### 3-Crew System

```
Product Idea
    ↓
┌─────────────────────────────────────────┐
│  1. IdeaExpansionCrew                   │
│  - Agent: idea_analyst                  │
│  - Tool: bocha_websearch_tool           │
│  - Output: Expanded product brief       │
└─────────────────────────────────────────┘
    ↓
┌─────────────────────────────────────────┐
│  2. TemplateSelectionCrew               │
│  - Agent: senior_react_engineer         │
│  - Tool: learn_landing_page_options     │
│  - Output: Template name                │
└─────────────────────────────────────────┘
    ↓
┌─────────────────────────────────────────┐
│  3. ContentCreationCrew                 │
│  - Agent: senior_content_editor         │
│  - Tools: read_file, write_file         │
│  - Output: Complete HTML landing page   │
└─────────────────────────────────────────┘
    ↓
Production-ready HTML
```

## Prerequisites

- Python 3.11+
- OpenAI API Key
- Bocha API Key (web search)

## Installation

```bash
uv sync
# or
pip install -e .
```

## Configuration

Copy `.env.example` to `.env`:

```env
# OpenAI
OPENAI_API_BASE=https://api.openai.com/v1
OPENAI_API_KEY=your_key
MODEL_NAME=gpt-4o-mini

# Search API
BOCHA_API_KEY=your_key

# MCP Server (auto-updated)
MCP_SERVER_URL=http://127.0.0.1:8150/sse
```


## Usage

### Method 1: Automated Testing (Recommended)

```bash
uv run test.py
```

**First run (automatic setup):**
```
🧪 Landing Page Generator Test Runner
==================================================
⚠️  Validation cache not found
📦 Setting up validation environment (2-3 minutes, one-time only)...
✅ Validation environment setup complete!
🚀 Starting MCP server...
✅ MCP server is ready at http://127.0.0.1:8150
📋 Found 3 test cases:
  1. wireless_earbuds_pro.json
  2. smart_home_camera.json
  3. robot_vacuum_slim.json
```

**Subsequent runs:**
```
✅ Validation cache already exists
🚀 Starting MCP server...
✅ MCP server is ready
```

**What test.py does:**
1. Auto-checks validation cache (`.validation_cache/`)
2. If missing, runs `setup_validation_env.py` automatically
3. Starts MCP server automatically
4. Executes all test cases sequentially
5. Reports final statistics (passed/failed)

### Method 2: Manual Execution

For more control:

#### Step 1: Setup Validation Cache (One-time)

```bash
# Create cache (reduces validation: 3-5 min → 30s)
python setup_validation_env.py

# Check cache status
python setup_validation_env.py --check

# Test cache functionality
python setup_validation_env.py --test

# Remove cache
python setup_validation_env.py --clean
```

**Cache benefits:**
- Pre-installs Jest, Babel, Testing Library
- Reused across all validation runs
- 90% faster validation

#### Step 2: Start MCP Server

**Terminal 1:**
```bash
# Auto-detect port and start
uv run mcp_server

# Specify port
uv run mcp_server --port 8151

# Don't update .env
uv run mcp_server --no-update-env
```

**Output:**
```
🔍 Auto-detected free port: 8150
✅ Updated .env with MCP_SERVER_URL
🚀 Starting MCP server on 127.0.0.1:8150
📡 SSE endpoint: http://127.0.0.1:8150/sse
```

**Available tools:**
- `bocha_websearch_tool` - Web search
- `scrape_and_summarize_website` - Web scraping
- `write_file_with_content` - File writing
- `read_file_content` - File reading
- `list_directory_contents` - Directory listing
- `learn_landing_page_options` - Template discovery
- `copy_landing_page_template_to_project_folder` - Template copying

#### Step 3: Run Orchestrator

**Terminal 2:**
```bash
# List test cases
python src/orchestrator/orchestrator.py --list-test-cases
python src/orchestrator/orchestrator.py -l

# Run specific test
python src/orchestrator/orchestrator.py --test-case wireless_earbuds_pro.json
python src/orchestrator/orchestrator.py -t smart_home_camera.json

# Configure retries (default: 5)
python src/orchestrator/orchestrator.py -t test.json --max-retries 3
```

**orchestrator.py responsibilities:**
- Load and parse test case JSON
- Orchestrate three AI crews
- Manage MCP tool connections
- Run quality assurance with auto-fixing
- Archive results to `test_results/`

## Test Case Format

```json
{
  "name": "wireless_earbuds_pro",
  "description": "Premium wireless earbuds with ANC",
  "category": "consumer_electronics",
  "idea": "High-end wireless earbuds with advanced ANC technology...",
  "key_features": [
    "Active noise cancellation",
    "30-hour battery life"
  ]
}
```

**Required:**
- `name`: Project identifier
- `description`: Brief summary
- `idea`: Detailed requirements (core field)

**Optional:**
- `category`: Classification
- `key_features`: Feature list


## AI Agent Workflow

### 1. IdeaExpansionCrew
**Agents:** Senior Idea Analyst, Senior Strategist

**Process:**
- Analyzes project concept and market trends
- Researches similar products/services
- Defines target audience and positioning
- Outputs comprehensive project specification

### 2. TemplateSelectionCrew
**Agent:** Senior React Engineer

**Process:**
- Reviews expanded idea and available templates
- Selects most appropriate template
- Copies template to `tmp/workdir/`
- Updates `package.json` with project metadata
- Returns component file list

### 3. ContentCreationCrew
**Agent:** Senior Content Editor

**Process:**
- Iterates through component files
- Generates customized content per component
- Preserves React/Next.js structure
- Performs quality checks

### 4. Quality Assurance (Automated)

**Validation checks:**
- Structure completeness
- Dependency verification  
- Build success (`npm run build`)
- Test execution (`npm test`)

**Automated fixes** (up to 5 retries):
- Invalid character removal (backslashes, zero-width spaces)
- Export corrections (named → default)
- TypeScript syntax removal from `.jsx`
- Missing imports addition
- Layout file creation
- Babel/Jest configuration

## Quality Scoring System

Each generated project receives an automatic quality score based on validation results.

**Scoring Criteria (Total: 100 points):**
- Structure Valid: 20 points
- Package.json Valid: 15 points
- Components Exist: 15 points
- Build Success: 30 points
- Test Success: 20 points

**Grade Scale:** A (90-100), B (80-89), C (70-79), D (60-69), F (0-59)

Scores are automatically calculated and included in `validation_results.json`.

## Output Structure

```
test_results/20251023_224748_smart_home_camera/
├── session_info.json                    # Metadata, exec time
├── smart_home_camera_generated_project.zip  # Complete Next.js project
├── validation_results.json              # Build/test results, errors, score
└── test_case.json                       # Original input
```

## Generated Project

Each project includes:

```
generated_project/
├── package.json              # Dependencies and scripts
├── tailwind.config.js       # Tailwind configuration
├── postcss.config.js        # PostCSS configuration
├── jest.config.js           # Testing configuration
├── .babelrc                 # Babel configuration
├── README.md                # Project documentation
└── src/
    ├── app/
    │   ├── layout.jsx       # Root layout
    │   ├── page.jsx         # Main page
    │   └── globals.css      # Global styles
    ├── components/          # React components
    └── __tests__/           # Unit tests
```

**Commands:**
```bash
npm install          # Install dependencies
npm run dev          # Start development server (localhost:3000)
npm run build        # Build for production
npm test             # Run tests
npm run test:watch   # Watch mode
```

## Available Templates

Located in `src/templates/`:

- **simple-hero**: Hero-focused layout for single value proposition
- **simple-product**: Product showcase with features and pricing
- **simple-service**: Service business emphasizing capabilities
- **simple-portfolio**: Portfolio showcasing projects
- **simple-contact**: Contact-focused page

## Execution Flow

```
1. Start (test.py or manual)
   ↓
2. Setup validation cache (if needed, auto)
   ↓
3. Start MCP server (auto or manual)
   ↓
4. IdeaExpansionCrew: Analyze → Requirements
   ↓
5. TemplateSelectionCrew: Select → Copy template
   ↓
6. ContentCreationCrew: Customize → Update components
   ↓
7. Quality Assurance: Build → Test → Auto-fix (up to 5 retries)
   ↓
8. Archive: ZIP → Save to test_results/
   ↓
9. Cleanup: Remove tmp/workdir/
```

## Troubleshooting

**Build failures:**
- Check `validation_results.json` for errors
- System auto-fixes most common issues
- Review generated files in ZIP archive

**Generation errors:**
- Verify API keys
- Check `session_info.json`
- Review error files in results directory

**Validation slow:**
- Run `python setup_validation_env.py`
- Verify cache with `--check` flag
- Cache reduces time from minutes to seconds

## Quality Scoring System

The project includes a comprehensive **scientific scoring system** in `scoring.py` that evaluates generated landing pages across 6 dimensions:

### Scoring Breakdown (100 points total)

| Dimension | Weight | Description |
|-----------|--------|-------------|
| **File Integrity** | 5 pts | File exists and has valid size |
| **Placeholder Replacement** | 15 pts | All template variables replaced |
| **Content Quality** | **30 pts** | **Most Important** - Text length (12), sections (8), depth (10) |
| **Template Structure** | 25 pts | Matches template sections and structure |
| **HTML Quality** | 15 pts | Valid syntax, required tags, semantic markup |
| **Styling & Design** | 10 pts | CSS classes, responsive, accessible |

**Scoring system highlights**:
- ✅ **Fine-grained linear scoring**: every ~100 characters contribute
- ✅ **11.5-point separation range**: distinguishes excellent (~97.5) vs. weaker (~86)
- ✅ **Multi-dimensional coverage**: 10+ sub-criteria across content and structure
- ✅ **Adjacent quality distinguishable**: ~2.9-point average gap between tiers

### Grading Scale

- **A+ (95-100)**: Outstanding
- **A (90-94)**: Excellent
- **B (75-89)**: Good to Above Average
- **C (70-74)**: Average (Passing threshold)
- **D (60-69)**: Below Average
- **F (<60)**: Failing

### Usage

```python
from scoring import calculate_comprehensive_score, print_score_report

# Calculate score from validation data
result = calculate_comprehensive_score(validation_data)

# Print detailed report
print_score_report(result)

# Access scoring details
print(f"Score: {result['total_score']}/100")
print(f"Grade: {result['grade']}")
print(f"Strengths: {result['summary']['strengths']}")
print(f"Suggestions: {result['summary']['improvement_suggestions']}")
```

The scoring system provides:
- ✅ **Detailed breakdown** by category
- ✅ **Strengths identification** (80%+ performance)
- ✅ **Weakness analysis** (<50% performance)
- ✅ **Actionable improvement suggestions**
- ✅ **Performance level** (Excellent/Good/Fair/Poor)

## Key Files

- **test.py** - Batch test runner (auto-setup)
- **src/orchestrator/orchestrator.py** - Main execution engine
- **src/tools/mcp_server.py** - MCP tool server
- **scoring.py** - Comprehensive quality scoring system
- **src/tools/html_validator.py** - HTML validation (uses scoring.py)
- **src/crews/** - Specialized AI agent crews
- **test_cases/*.json** - Test case definitions

## Performance

- **Without cache**: 3-5 minutes per validation
- **With cache**: ~30 seconds per validation
- **Speed-up**: 10x faster
- **Test execution**: ~6-7 minutes per project (including AI generation)

## Documentation

- [CrewAI](https://docs.crewai.com/)
- [Model Context Protocol](https://modelcontextprotocol.io/)
- [Next.js](https://nextjs.org/docs)

