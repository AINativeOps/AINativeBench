# Advanced Markdown Features

## Table of Contents

1. [Headings](#headings)
2. [Complex Lists](#complex-lists)
3. [Code & Tables](#code-tables)
4. [Images & Links](#images-links)

---

## Headings

# H1 with **Bold** and `Code`
## H2 with *Italic* and [Link](http://example.com)
### H3 with ~~Strike~~ and Multiple Features
#### H4 Normal Heading

---

## Complex Lists

Nested structure with multiple features:

+ **Category A**
  - Item with `code_snippet`
  - Item with [external link](http://example.com)
  - Item with *emphasis* and **bold**
    * Deep nested with `more_code`
    * Deep nested with ~~deprecated~~
+ **Category B**
  1. Ordered sub-item with `function()`
  2. Ordered sub-item with **importance**
  3. Ordered sub-item with [reference](http://ref.example.com)

---

## Code & Tables

| Language | Syntax | Documentation |
| -------- | ------ | ------------- |
| **JavaScript** | `const x = 5;` | [MDN](https://developer.mozilla.org) |
| **Python** | `x = 5` | [Python Docs](https://docs.python.org) |
| **Ruby** | `x = 5` | [Ruby Docs](https://ruby-doc.org) |

Example code:

```python
# **Important** function
def calculate(a, b):
    """Calculate sum with *validation*"""
    return a + b
```

---

## Images & Links

Gallery with descriptions:

+ **Main Image**: ![Main](https://via.placeholder.com/200)
+ *Secondary*: [![Clickable](https://via.placeholder.com/150)](http://example.com)
+ Reference: See [more images](http://gallery.example.com)

---

## Blockquotes with Everything

> **Important Note**: This quote contains multiple features:
> 
> + List item with `code`
> + List item with *emphasis*
> + List item with [link](http://example.com)
> 
> Code in quote:
> ```js
> const example = "value";
> ```
> 
>> Nested quote with **bold**, *italic*, and `code`.
