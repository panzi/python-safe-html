# Safe HTML

Strip HTML of unsafe constructs like scripts and styles.

This uses Python's built-in HTML parser and isn't a fully HTML5 compliant HTML
parser, but it does handle known void tags (like `<img>`) and the most common
cases of non-nestable auto-closing tags (like `<p>`). The output will have
balanced start and end tags.

This is based on an allow-list for tags and attributes. Unknown tags/attributes
are discarded. You can pass your own list of tags/attributes in case you need
something different than the defaults. The defaults do not include SVG or MathML
support.

## Example

```Python
html = '''<a href="javascript:alert('pwned')">Hello</a> <a href="https://example.com/" onclick="alert('pwned')">World</a>'''
html = safe_html(html)
print(html)
```

**Output:**
```HTML
<a rel="noopener noreferer">Hello</a> <a href="https://example.com/" rel="noopener noreferer">World</a>
```
