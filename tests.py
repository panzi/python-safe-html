#!/usr/bin/env python3

from typing import NotRequired, TypedDict
from collections.abc import Container, Mapping
from panzi_safe_html import safe_html, RelAction, DEFAULT_ALLOWED, FORM_TAGS, DEFAULT_UNWRAP

import re
import unittest

class Args(TypedDict):
    allowed: NotRequired[Mapping[str|None, Container[str]]|list[str]|set[str]|frozenset[str]]
    allowed_pis: NotRequired[Container[str]]
    allowed_schemes: NotRequired[Container[str]]
    allow_comments: NotRequired[bool]
    allow_data: NotRequired[bool]
    unwrap: NotRequired[Container[str]]
    rel: NotRequired[str]
    rel_action: NotRequired[RelAction]
    scripting: NotRequired[bool]

class TestData(TypedDict):
    name: NotRequired[str]
    html: str
    result: str
    args: NotRequired[Args]

_UNSAFE_TEST_DATA: list[TestData] = [
    {
        'name': 'Simple script tag',
        'html': '''H<script>alert("pwned")</script>ello <noscript>World</noscript>''',
        'result': 'Hello World',
    },
    {
        'name': 'JavaScript Link',
        'html': '''<a href="javascript:alert('pwned')">Hello</a> World''',
        'result': '<a>Hello</a> World',
    },
    {
        'name': 'Multiline script tag',
        'html': '''Hello<script
type = " text/javascript"
>
// <!--
alert("pwned")
// -->
</script> World''',
        'result': 'Hello World',
    },
    {
        'name': 'Event Handlers',
        'html': '''<div onclick="alert('pwned')">Hello</div> <img onerror = "
        alert('pwned')
        "
        >World''',
        'result': '<div>Hello</div> <img>World',
    },
    {
        'name': 'No data-* attributes',
        'html': '<div data-foo="1" data-bar-baz="2">Hello World</div>',
        'result': '<div>Hello World</div>',
    },
    {
        'name': 'Allow data-* attributes',
        'args': { 'allow_data': True },
        'html': '<div data-foo="1" data-bar-baz="2">Hello World</div>',
        'result': '<div data-foo="1" data-bar-baz="2">Hello World</div>',
    },
    {
        'name': 'No data: URLs',
        'html': '<img src=" DATA:image/png;base64,xxx ">',
        'result': '<img>',
    },
    {
        'name': 'Allow data: URLs',
        'args': { 'allowed_schemes': {'http', 'https', 'mailto', 'data'} },
        'html': '<img src=" DATA:image/png;base64,xxx ">',
        'result': '<img src="DATA:image/png;base64,xxx">',
    },
    {
        'name': 'No http: URLs',
        'args': { 'allowed_schemes': {'https', 'mailto'} },
        'html': '<img src=" http://example.com/image1.jpeg " srcset=" HTTP://example.com/image1.jpeg 1x,  HTTPS://example.com/image2.jpeg 2x ">',
        'result': '<img srcset="https://example.com/image2.jpeg 2x">',
    },
    {
        'name': 'Forms, but not JavaScript action',
        'args': { 'allowed': { **DEFAULT_ALLOWED, **FORM_TAGS }, 'unwrap': DEFAULT_UNWRAP - {'form'} },
        'html': '''<FORM action=" JavaScript:alert('pwned') " onsubmit ="alert('pwned')"><button type="submit">Submit</button></FORM>''',
        'result': '<form><button type="submit">Submit</button></form>',
    },
    {
        'name': 'README Example',
        'html': '''\
<a href="javascript:alert('pwned')">Hello</a>
<a href="https://example.com/" onclick="alert('pwned')">World</a>''',
        'result': '''\
<a>Hello</a>
<a href="https://example.com/" rel="noopener noreferrer">World</a>''',
    },
    {
        'name': 'commnet',
        'html': '<!-- comment -->',
        'result': '',
    },
    {
        'name': 'doctype',
        'html': '<!DOCTYPE html>',
        'result': '',
    },
    {
        'name': 'processing instruction',
        'html': '<?xml version="1.0" encoding="UTF-8" ?>',
        'result': '',
    },
    {
        'name': 'cdata',
        'html': '<![CDATA[ <foo> ]]>',
        'result': '',
    },
    {
        'name': 'strip comments',
        'html': 'Hello<!-- foo\n bar --> World',
        'result': 'Hello World',
    },
    {
        'name': 'allow comments',
        'args': { 'allow_comments': True },
        'html': 'Hello<!-- foo\n bar --> World',
        'result': 'Hello<!-- foo\n bar --> World',
    },
    {
        'name': 'ignore comments in dropped element',
        'args': { 'allow_comments': True },
        'html': 'Hello<dropped-element><!-- comment --></dropped-element> World',
        'result': 'Hello World',
    },
    {
        'name': 'strip processing instructions',
        'html': '''<?xml version="1.0" encoding="UTF-8"?>\n<b onclick="alert('pwned')">Hello <?start name="foo">World<?end></b>''',
        'result': '\n<b>Hello World</b>',
    },
    {
        'name': 'allow certain processing instructions',
        'args': { 'allowed_pis': { 'start', 'end' } },
        'html': '''<?xml version="1.0" encoding="UTF-8"?>\n<b onclick="alert('pwned')">Hello <?start name="foo">World<?end></b>''',
        'result': '\n<b>Hello <?start name="foo">World<?end></b>',
    },
    {
        'name': 'ignore processing instructions in dropped element',
        'args': { 'allowed_pis': { 'start', 'end' } },
        'html': 'Hello<dropped-element><?start name="foo">text<?end></dropped-element> World',
        'result': 'Hello World',
    },

    # TODO: more tests
]

_BROKEN_TEST_DATA: list[TestData] = [
    {
        'name': 'Empty',
        'html': '',
        'result': '',
    },
    {
        'name': 'broken <',
        'html': 'foo < bar',
        'result': 'foo &lt; bar',
    },
    {
        'name': 'broken >',
        'html': 'foo > bar',
        'result': 'foo &gt; bar',
    },
    {
        'name': 'broken &',
        'html': 'foo & bar',
        'result': 'foo &amp; bar',
    },
    {
        'name': 'broken entity',
        'html': 'foo &nosuchentity; bar',
        'result': 'foo &amp;nosuchentity; bar',
    },
    {
        'name': 'paragraphs',
        'html': '''\
<p>par 1
<p>par 2 <b>bold <i>bold and italic
<p>par 3
''',
        'result': '''\
<p>par 1
</p><p>par 2 <b>bold <i>bold and italic
</i></b></p><p>par 3
</p>''',
    },
    {
        'name': 'definition lists',
        'html': '''\
<dl>
<dt>thing 1</dt>
<dd>def 1
<dt>thing 2
<dt>thing 3
<dd>def <b><i>3
<dt>thing 4
''',
        'result': '''\
<dl>
<dt>thing 1</dt>
<dd>def 1
</dd><dt>thing 2
</dt><dt>thing 3
</dt><dd>def <b><i>3
</i></b></dd><dt>thing 4
</dt></dl>''',
    },
    {
        'name': 'self closing void',
        'html': '<img/>',
        'result': '<img>',
    },
    {
        'name': 'self closing non-void',
        'html': '<p/>',
        'result': '<p></p>',
    },
    {
        'name': 'void with close tag',
        'html': '<br></br>',
        'result': '<br><br>',
    },
    {
        'name': 'wrong nesting',
        'html': '<p><details></details></p>',
        'result': '<p></p><details></details><p></p>',
    },
    {
        'name': 'stray close tags',
        'html': '</br></p>',
        'result': '<br><p></p>',
    },
]

class TestUnsafeHtml(unittest.TestCase):
    """
    Testing stripping unsafe constructs from HTML.
    """

class TestBrokenHtml(unittest.TestCase):
    """
    Testing fixing of broken HTML.
    """

NON_IDENT = re.compile(r'[^a-zA-Z0-9_]')
UNDERLINES = re.compile(r'__+')

def _non_ident_sub(m: re.Match[str]) -> str:
    match m[0]:
        case '<': return 'less_than'
        case '>': return 'greater_than'
        case '&': return 'ampersand'
        case _: return '_'

def _make_test_func(cls: type, test_index: int, test_data: TestData) -> None:
    html = test_data['html']
    args = test_data.get('args')
    name = test_data.get("name") or f'Test {test_index + 1}'
    expected = test_data['result']

    def test_func(self: unittest.TestCase):
        actual = safe_html(html, **args) if args else safe_html(html)
        self.assertEqual(expected, actual)

    func_name = UNDERLINES.sub('_', NON_IDENT.sub(_non_ident_sub, name)).strip('_').casefold().removeprefix('test_')
    func_name = f'test_{func_name}'
    test_func.__name__ = func_name
    test_func.__doc__ = name

    if hasattr(cls, func_name):
        raise NameError(f'name conflict for {cls.__name__}.{func_name}')

    setattr(cls, func_name, test_func)

for _test_index, _test_data in enumerate(_UNSAFE_TEST_DATA):
    _make_test_func(TestUnsafeHtml, _test_index, _test_data)

for _test_index, _test_data in enumerate(_BROKEN_TEST_DATA):
    _make_test_func(TestBrokenHtml, _test_index, _test_data)

if __name__ == '__main__':
    unittest.main()
