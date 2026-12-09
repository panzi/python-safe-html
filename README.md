# Panzi Safe HTML

[![CI](https://img.shields.io/github/actions/workflow/status/panzi/python-safe-html/tests.yml?branch=main&logo=github&label=CI)](https://github.com/panzi/python-safe-html/actions/workflows/tests.yml)
[![pypi](https://img.shields.io/pypi/v/panzi-safe-html.svg)](https://pypi.org/project/panzi-safe-html/)
[![Release](https://img.shields.io/github/v/tag/panzi/python-safe-html)](https://github.com/panzi/python-safe-html/tags)
[![GNU Lesser General Public License Version 2.1](https://img.shields.io/github/license/panzi/python-safe-html?_=1)](https://github.com/panzi/python-safe-html/blob/main/LICENSE.txt)

Strip HTML of unsafe constructs like scripts and styles.

This uses Python's built-in HTML parser which isn't fully HTML5 compliant, but this
library does handle known void tags (like `<img>`) and the most common cases of
non-nestable auto-closing tags (like `<p>`). The output will have balanced start
and end tags.

This is based on an allow-list for tags and attributes. Unknown tags/attributes
are discarded. You can pass your own list of tags/attributes in case you need
something different than the defaults. The defaults do not support SVG or MathML.

## Installation

<table>
<thead>
<tr><th>pip</th><th>uv</th></tr>
</thead>
<tbody><tr><td>

```
pip install panzi-safe-html
```

</td><td>

```
uv add panzi-safe-html
```

</td></tr></tbody>
</table>

## Examples

```Python
from panzi_safe_html import safe_html

html = '''\
<a href="javascript:alert('pwned')">Hello</a>
<a href="https://example.com/" onclick="alert('pwned')">World</a>'''
html = safe_html(html)
print(html)
```

**Output:**
```HTML
<a>Hello</a>
<a href="https://example.com/" rel="noopener noreferrer">World</a>
```

This library also improves some sloppy HTML, e.g.:

<table>
<thead><tr><th>Input</th><th>Output</th></tr></thead>
<tbody>
<tr><td>

```HTML
<br/>
```

</td><td>

```HTML
<br>
```

</td></tr>

<tr><td>

```HTML
</p>
```

</td><td>

```HTML
<p></p>
```

</td></tr>

<tr><td>

```HTML
<ul>
<li>item 1
<li>item 2
```

</td><td>

```HTML
<ul>
<li>item 1
</li><li>item 2
</li></ul>
```

</td></tr>

<tr><td>

```HTML
<p><b>Paragraph
<dl>
  <dd>Thing
  <dt>Definition
```

</td><td>

```HTML
<p><b>Paragraph
</b></p><dl>
  <dd>Thing
  </dd><dt>Definition
</dt></dl>
```

</td></tr>

</tbody>
</table>

You can also run the module as a CLI command (see `--help` for all options):

```bash
python -m panzi_safe_html unsafe.html --output safe.html
```

## API

```Python
def safe_html(
    html: str,
    *,
    allowed: Mapping[str|None, Container[str]]|list[str]|set[str]|frozenset[str] = DEFAULT_ALLOWED,
    allowed_pis: Container[str] = DEFAULT_ALLOWED_PIS,
    allowed_schemes: Container[str] = DEFAULT_ALLOWED_SCHEMES,
    allow_comments: bool = False,
    allow_data: bool = False,
    unwrap: Container[str] = DEFAULT_UNWRAP,
    rel: str = DEFAULT_REL,
    rel_action: RelAction = RelAction.Replace,
    scripting: bool = False,
) -> str:
```

Remove unsafe constucts like scripts, styles, and forms form HTML.

Does not support namespaces.

Any `Container[str]` parameter is probably best passed as `set[str]`, because the `in` operator
is used on it a lot.

**Args:**

* **html:** The unsafe HTML to clean up.

* **allowed:** The allowed HTML tags and their allowed attributes (`Mapping[str|None, Container[str]]`).
  Common attributes that are allowed on all elements are passed via the `None` key. Instead of a
  mapping you can pass a list of tag names (`list[str]|set[str]|frozenset[str]`) and it will take
  default allowed attributes for those tags.

* **allowed_pis:** Allowed processing instructions. Default: `{}`

* **allowed_schemes:** The URL schemes that are allowed in links and embedded media. Relative (`/foo`,
  `bar.html`, `#element`) and scheme-relative (`//example.com/`) URLs are always allowed.
  Default: `{'http', 'https', 'mailto'}`

* **allow_comments:** Allow `<!-- comments -->`. Default: `False`

* **allow_data:** Allow `data-*` attributes. Default: `False`

* **unwrap:** A list of tags to unwrap. Unwrapping means that the start and end tag are ommited, but
  the content of the element is included in the output.

* **rel:** The value for `rel` attributes of `<a>` elements. Default: `"noopener noreferrer"`

* **rel_action:** Action to perform on `rel` attributes of `<a>` elements.
  - `RelAction.Keep`: keep the original value of the `rel` attribute
  - `RelAction.Replace` (default): replace the value of the `rel` attribute with the passed value
  - `RelAction.Append`: append the passed value to the value of the `rel` attribute

  If there was no `rel` attribute it is added, but only if there is a `href` attribute.

* **scripting:** If scripting is False (the default), the content of the noscript element
  is parsed normally; if it’s true, it’s returned as is without being parsed.
  Requires Python >=3.14.1

**Returns:** The cleaned safe HTML.

```Python
class SafeHtmlParser(HTMLParser):
    def __init__(
        self,
        output: TextIO,
        *,
        allowed: Mapping[str|None, Container[str]]|list[str]|set[str]|frozenset[str] = DEFAULT_ALLOWED,
        allowed_pis: Container[str] = DEFAULT_ALLOWED_PIS,
        allowed_schemes: Container[str] = DEFAULT_ALLOWED_SCHEMES,
        allow_comments: bool = False,
        allow_data: bool = False,
        unwrap: Container[str] = DEFAULT_UNWRAP,
        rel: str = DEFAULT_REL,
        rel_action: RelAction = RelAction.Replace,
        scripting: bool = False,
    ) -> None:
      ...

    def feed(self, data: str) -> None:
      ...

    def close(self) -> None:
      ...
```

If you don't want to simply process a HTML string, but want to process a larger
file and directly write the output to a file again you can use the `SafeHtmlParser`
class instead. The arguments of the constructor are the same as for the
`safe_html()` function, except for the `output` parameter (`TextIO`).

Don't forget to call the `close()` method at the end to ensure all buffered data
is processed. The class implements the context manager protocol so you can use
`with` for automatically calling the `close()` method.

**Example:**

```Python
from panzi_safe_html import SafeHtmlParser

with (open('unsafe.html', 'rt') as infp,
      open('safe.html', 'wt') as outfp,
      SafeHtmlParser(outfp) as parser):
    for line in infp:
        parser.feed(line)
```
