#!/usr/bin/env python3

from typing import NotRequired, TypedDict, Mapping, Iterable
from panzi_safe_html import safe_html, RelAction, DEFAULT_ALLOWED, FORM_TAGS, DEFAULT_UNWRAP

import re
import unittest

class Args(TypedDict):
    allowed: NotRequired[Mapping[str|None, Iterable[str]]|list[str]]
    allowed_schemes: NotRequired[Iterable[str]]
    allow_data: NotRequired[bool]
    unwrap: NotRequired[Iterable[str]]
    rel: NotRequired[str]
    rel_action: NotRequired[RelAction]
    scripting: NotRequired[bool]

class TestData(TypedDict):
    name: NotRequired[str]
    html: str
    result: str
    args: NotRequired[Args]

_TEST_DATA: list[TestData] = [
    {
        'name': 'Empty',
        'html': '',
        'result': '',
    },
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
    }

    # TODO: more tests
]

class SafeHtmlTests(unittest.TestCase):
    pass

NON_IDENT = re.compile(r'[^a-zA-Z0-9_]+')

def _make_test_func(test_index: int, test_data: TestData) -> None:
    html = test_data['html']
    args = test_data.get('args')
    name = test_data.get("name") or f'Test {test_index + 1}'
    expected = test_data['result']

    def test_func(self: SafeHtmlTests):
        actual = safe_html(html, **args) if args else safe_html(html)
        self.assertEqual(expected, actual)

    func_name = NON_IDENT.sub('_', name).strip('_').casefold().removeprefix('test_')
    func_name = f'test_{func_name}'
    test_func.__name__ = func_name
    test_func.__doc__ = name

    if hasattr(SafeHtmlTests, func_name):
        raise NameError(f'name conflict for {func_name}')

    setattr(SafeHtmlTests, func_name, test_func)

for _test_index, _test_data in enumerate(_TEST_DATA):
    _make_test_func(_test_index, _test_data)

if __name__ == '__main__':
    unittest.main()
