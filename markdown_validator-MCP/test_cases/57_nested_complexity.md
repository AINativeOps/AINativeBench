# Deep Nesting Test

## Lists in Lists in Lists

1. **Level 1** item with `code`
   + Level 2 *unordered* item
     - Level 3 item with [link](http://example.com)
       * Level 4 **bold** item
         + Level 5 `code_example`
   + Back to level 2
2. **Level 1** second item
   + Nested with **bold** and *italic*
     - Further nested with `code` and [link](http://example.com)

---

## Blockquotes in Blockquotes

> **Level 1** quote
> + List in quote with `code`
> + List in quote with *emphasis*
> 
>> **Level 2** nested quote
>> 1. Ordered list with [link](http://example.com)
>> 2. Ordered list with `code_snippet`
>> 
>>> **Level 3** deep quote
>>> - Deep list with **bold** and `code`
>>> - Deep list with *italic* and [link](http://example.com)

---

## Tables with Everything

| **Header 1** | *Header 2* | `Header 3` | [Header 4](http://h4.com) |
| ------------ | ---------- | ---------- | ------------------------- |
| **Bold** cell | *Italic* cell | `code` cell | [link](http://example.com) cell |
| Cell with **bold** and `code` | Cell with *italic* and [link](http://example.com) | ~~strike~~ and `code` | Mixed **all** *features* `here` |
| Nested list:<br>+ Item 1<br>+ Item 2 | Code block:<br>`code here` | Link: [text](http://example.com) | **Bold** with *italic* |

---

## Code Blocks with Context

**Important code example** with *detailed* explanation:

```javascript
// This function is **important**
// Use it for *special* cases
function complex(param) {
  const result = param + 1; // `inline` comment
  return result;
}
```

After code, see [documentation](http://docs.example.com) for more details.
