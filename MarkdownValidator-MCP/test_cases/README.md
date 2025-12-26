# MarkdownValidator-MCP

This directory contains test cases for evaluating markdown parsing and rendering systems. Each test case represents a specific markdown syntax pattern or combination of features designed to validate parser behavior and output correctness.

## Test Case Format

All test cases are stored as Markdown (`.md`) files following CommonMark specification with extended syntax support. Each file is a self-contained document testing specific markdown features or feature combinations.

### Document Structure

```markdown
# Heading
[Content sections with markdown syntax]
```

### Content Categories

Test cases are organized into six complexity tiers:

1. **Single Feature Tests (Files 01-23)**: Isolated markdown syntax elements
2. **Two-Feature Combinations (Files 24-40)**: Interactions between two syntax types
3. **Three-Feature Combinations (Files 41-54)**: Complex multi-syntax interactions
4. **Comprehensive Documents (Files 55-60)**: Real-world document patterns
5. **Edge Cases (Files 61-70)**: Boundary conditions and stress tests
6. **Specialized Tests (Files 71-80)**: Specific scenarios and extreme cases

## Syntax Coverage

### Basic Markdown Elements

**Headings**
- Purpose: Test ATX-style heading parsing (levels 1-6)
- Coverage: All heading levels with and without inline formatting
- Variants: Plain headings, headings with emphasis, code, and links

**Emphasis and Strong Emphasis**
- Purpose: Test inline text formatting
- Coverage: Bold (asterisk and underscore), italic (asterisk and underscore), strikethrough
- Variants: Single emphasis, nested emphasis, combined emphasis types

**Lists**
- Purpose: Test ordered and unordered list parsing
- Coverage: Unordered lists (+, -, *), ordered lists (numeric), task lists (checkbox syntax)
- Variants: Simple lists, nested lists, lists with inline formatting, mixed list types

**Code**
- Purpose: Test code representation in multiple formats
- Coverage: Inline code (backticks), indented code blocks (4-space indent), fenced code blocks (triple backticks)
- Variants: Plain code, syntax-highlighted code (language-specific), code in other elements

**Links and Images**
- Purpose: Test hyperlink and image syntax
- Coverage: Inline links, reference-style links, automatic links, images with alt text
- Variants: Basic links, links with titles, linked images, links with emphasis

**Tables**
- Purpose: Test table parsing and alignment
- Coverage: Basic tables, column alignment (left, center, right)
- Variants: Tables with inline formatting, tables with code and links

**Blockquotes**
- Purpose: Test quoted content parsing
- Coverage: Single-level quotes, nested quotes, quotes with other elements
- Variants: Plain quotes, quotes with lists, quotes with code blocks

**Horizontal Rules**
- Purpose: Test thematic break syntax
- Coverage: All three formats (---, ***, ___)
- Variants: Rules as section separators

### Extended Markdown Features

**Footnotes**
- Purpose: Test reference-style annotation syntax
- Coverage: Numeric footnotes, inline footnotes, multi-paragraph footnotes
- Variants: Simple footnotes, footnotes with formatting

**Definition Lists**
- Purpose: Test term-definition pair syntax
- Coverage: Standard format (:), compact format (~)
- Variants: Simple definitions, definitions with code blocks

**Subscript and Superscript**
- Purpose: Test scientific notation support
- Coverage: Subscript (~text~), superscript (^text^)
- Variants: Chemical formulas, mathematical expressions

**Inserted and Marked Text**
- Purpose: Test content highlighting syntax
- Coverage: Inserted text (++text++), marked text (==text==)
- Variants: Inline usage, combined with other formatting

**Custom Containers**
- Purpose: Test block-level custom syntax
- Coverage: Container syntax (:::type ... :::)
- Variants: Warning, info, and custom container types

**Abbreviations**
- Purpose: Test abbreviation expansion
- Coverage: Abbreviation definition syntax (*[ABBR]: expansion)
- Variants: Single and multiple abbreviations

**Emoji**
- Purpose: Test emoji shortcode parsing
- Coverage: Named emoji (:name:), emoticon shortcuts
- Variants: Various emoji types and emoticons

### Special Cases

**HTML in Markdown**
- Purpose: Test raw HTML passthrough
- Coverage: Inline HTML tags, HTML blocks, HTML comments
- Variants: Common HTML elements within markdown

**Escape Sequences**
- Purpose: Test character escaping
- Coverage: Backslash escapes for special characters
- Variants: All escapable markdown characters

**Line Breaks and Paragraphs**
- Purpose: Test whitespace handling
- Coverage: Soft line breaks, hard line breaks (double space), paragraph breaks
- Variants: Various spacing patterns

**Edge Cases**
- Purpose: Test parser robustness
- Coverage: Empty elements, special characters, extreme nesting, long content
- Variants: Boundary conditions and stress scenarios

## Data Source and Collection

The test cases in this directory are derived from the markdown-it demonstration page. The dataset collection process:

1. **Source**: Official markdown-it demo at https://markdown-it.github.io/
2. **Extraction Method**: Manual extraction of syntax examples from the demo document
3. **Segmentation**: Individual markdown features were isolated into separate test files
4. **Combination**: Features were systematically combined to create multi-feature test cases
5. **Organization**: Test cases arranged in ascending complexity order (simple to complex)
6. **Validation**: Each test case manually verified for correct markdown syntax

### Collection Methodology

**Phase 1: Feature Isolation (Files 01-23)**
- Each distinct markdown syntax element from the demo was extracted
- Created standalone test files for individual features
- Ensured each file focuses on a single syntax concept

**Phase 2: Pairwise Combinations (Files 24-40)**
- Selected commonly co-occurring feature pairs
- Generated test files combining two syntax types
- Covered interactions like "lists with code" and "tables with emphasis"

**Phase 3: Multi-Feature Integration (Files 41-54)**
- Combined three or more features in single documents
- Tested complex nesting scenarios
- Verified feature interaction behavior

**Phase 4: Real-World Patterns (Files 55-60)**
- Created documents mimicking actual use cases
- Included API documentation, README files, and blog posts
- Tested production-like markdown patterns

**Phase 5: Boundary Testing (Files 61-70)**
- Designed edge cases for parser stress testing
- Included empty elements, special characters, and extreme nesting
- Tested all syntax variations comprehensively

**Phase 6: Specialized Scenarios (Files 71-80)**
- Minimal documents for basic parser validation
- Long-form content for performance testing
- Ultimate comprehensive test combining all features

This systematic approach ensures comprehensive coverage of markdown syntax while maintaining test case independence and reproducibility.

## File Organization

Test case files follow a sequential naming convention:

**Pattern**: `{number}_{description}.md`

**Range**: 01 to 80

**Examples**:
- `01_headings.md` - Basic heading syntax
- `25_lists_emphasis.md` - Lists combined with emphasis
- `58_real_world_doc.md` - Real-world API documentation pattern
- `80_ultimate_comprehensive.md` - All features combined

### Naming Convention

**Numeric Prefix**: Two-digit zero-padded number (01-80) indicating test sequence and complexity tier

**Description Suffix**: Underscore-separated descriptive name indicating tested features

**Extension**: `.md` for Markdown format

This naming structure enables:
- Sequential execution in complexity order
- Quick identification of tested features
- Alphabetical sorting by complexity
- Programmatic test discovery and filtering

## Usage

These test cases serve multiple purposes:

- **Parser Validation**: Verify markdown parser correctness and specification compliance
- **Rendering Engine Testing**: Validate HTML output generation from markdown input
- **Feature Coverage Analysis**: Identify supported and unsupported syntax features
- **Regression Testing**: Detect parsing behavior changes across versions
- **Performance Benchmarking**: Measure parser speed with varying document complexity
- **Documentation**: Demonstrate markdown syntax support and capabilities

## Execution Trace Example

![Execution Trace](trace_demo.png)
