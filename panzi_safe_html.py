#!/usr/bin/env python3

#    python-safe-html - Strip HTML of unsafe constructs.
#    Copyright (C) 2026 Mathias Panzenböck
#
#    This library is free software; you can redistribute it and/or
#    modify it under the terms of the GNU Lesser General Public
#    License as published by the Free Software Foundation; either
#    version 2.1 of the License, or (at your option) any later version.
#
#    This library is distributed in the hope that it will be useful,
#    but WITHOUT ANY WARRANTY; without even the implied warranty of
#    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the GNU
#    Lesser General Public License for more details.
#
#    You should have received a copy of the GNU Lesser General Public
#    License along with this library; if not, see <https://www.gnu.org/licenses/>.

from typing import Final, TextIO, Self
from collections.abc import Callable, Container, Mapping
from enum import Enum
from html import escape as h
from html.parser import HTMLParser
from io import StringIO
from urllib.parse import urlparse

import re

__all__ = 'RelAction', 'SafeHtmlParser', 'safe_html',

NAME_START_CHAR = r'''
    : | [A-Z] | _ | [a-z] | [\xC0-\xD6] | [\xD8-\xF6] |
    [\u00F8-\u02FF] | [\u0370-\u037D] | [\u037F-\u1FFF] |
    [\u200C-\u200D] | [\u2070-\u218F] | [\u2C00-\u2FEF] |
    [\u3001-\uD7FF] | [\uF900-\uFDCF] | [\uFDF0-\uFFFD] |
    [\U00010000-\U000EFFFF]
'''

NAME_CHAR = f'''
    {NAME_START_CHAR} | - | \\. | [0-9] | \xB7 | [\u0300-\u036F] |
    [\u203F-\u2040]
'''

NAME = f'(?:{NAME_START_CHAR}) (?:{NAME_CHAR})*'

NAME_RE = re.compile(NAME, re.VERBOSE)
NAME_match = NAME_RE.match

class RelAction(Enum):
    Keep = 'keep'
    Replace = 'replace'
    Append = 'append'

_SELF_CLOSING: frozenset[str] = frozenset((
    'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta',
    'param', 'source', 'track', 'wbr',
))

# TODO: The logic around is more complicated than what I implemented.
_CLOSE_OPTIONAL: frozenset[str] = frozenset((
    'dd', 'dt', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'li', 'option', 'p',
))

_NOT_IN_P: frozenset[str] = frozenset((
    'address', 'article', 'aside', 'blockquote', 'dd', 'details', 'div', 'dl',
    'dt', 'fieldset', 'figcaption', 'figure', 'footer', 'form', 'h1', 'h2',
    'h3', 'h4', 'h5', 'h6', 'header', 'hgroup', 'hr', 'li', 'main', 'nav', 'ol',
    'p', 'pre', 'section', 'table', 'tbody', 'tfoot', 'thead', 'tr', 'ul',
))

_SRC_ATTR: frozenset[str] = frozenset(('src', ))
_HREF_ATTR: frozenset[str] = frozenset(('href', ))
_BACKGROUND_ATTR: frozenset[str] = frozenset(('background', ))
_CITE_ATTR: frozenset[str] = frozenset(('cite', ))

_URL_ATTRS: dict[str, Container[str]] = {
    'form': frozenset(('action', )),
    'a':    _HREF_ATTR,
    'link': _HREF_ATTR,
    'area': _HREF_ATTR,
    'base': _HREF_ATTR,
    'script': _SRC_ATTR,
    'video':  _SRC_ATTR,
    'audio':  _SRC_ATTR,
    'source': _SRC_ATTR,
    'track':  _SRC_ATTR,
    'embed':  _SRC_ATTR,
    'frame':  _SRC_ATTR,
    'iframe': frozenset(('longdesc', 'src')),
    'img': frozenset(('longdesc', 'src')),
    'object': frozenset(('data', )),
    'q':          _CITE_ATTR,
    'blockquote': _CITE_ATTR,
    'del': _CITE_ATTR,
    'ins': _CITE_ATTR,
    'body':  _BACKGROUND_ATTR,
    'table': _BACKGROUND_ATTR,
    'th': _BACKGROUND_ATTR,
    'td': _BACKGROUND_ATTR,
    'input': frozenset(('formaction', 'src')),
    'button': frozenset(('formaction', )),

    # MathML
    'annotation': _SRC_ATTR,
    'annotation-xml': _SRC_ATTR,
    # all MathML elements can have `href`, which turns them into links (deprecated)
    # TODO: MathML support

    # SVG
    'feimage': _HREF_ATTR,
    'image': _HREF_ATTR,
    # TODO: SVG support
}

_EMPTY_SET: Container[str] = frozenset()

_TD_ATTRS = frozenset(('colspan', 'rowspan'))

DEFAULT_ALLOWED_PIS: Final[Container[str]] = frozenset()

DEFAULT_ALLOWED_SCHEMES: Final[Container[str]] = frozenset(('http', 'https', 'mailto'))

DEFAULT_ALLOWED: Final[Mapping[str|None, Container[str]]] = {
    None: frozenset(('lang', 'dir', 'title', 'aria-label', 'aria-hidden', 'aria-description', 'aria-braillelabel', 'aria-brailleroledescription')),
    'b': _EMPTY_SET,
    'i': _EMPTY_SET,
    'u': _EMPTY_SET,
    's': _EMPTY_SET,
    'strike': _EMPTY_SET, # deprecated
    'strong': _EMPTY_SET,
    'em': _EMPTY_SET,
    'q':          _CITE_ATTR,
    'blockquote': _CITE_ATTR,
    'table': _EMPTY_SET,
    'caption': _EMPTY_SET,
    'tr': _EMPTY_SET,
    'thead': _EMPTY_SET,
    'tbody': _EMPTY_SET,
    'tfoot': _EMPTY_SET,
    'th': _TD_ATTRS,
    'td': _TD_ATTRS,
    'col': frozenset(('span', )),
    'colgroup': _EMPTY_SET,
    'main': _EMPTY_SET,
    'nav': _EMPTY_SET,
    'section': _EMPTY_SET,
    'p': _EMPTY_SET,
    'h1': _EMPTY_SET,
    'h2': _EMPTY_SET,
    'h3': _EMPTY_SET,
    'h4': _EMPTY_SET,
    'h5': _EMPTY_SET,
    'h6': _EMPTY_SET,
    'hgroup': _EMPTY_SET,
    'footer': _EMPTY_SET,
    'a': frozenset(('href', 'target', 'rel', 'download')),
    'img': frozenset(('alt', 'src', 'srcset', 'width', 'height', 'usemap', 'sizes')),
    'video': frozenset(('controls', 'src', 'width', 'height')),
    'audio': frozenset(('controls', 'src')),
    'source': frozenset(('src', 'srcset', 'media')),
    'track': frozenset(('default', 'kind', 'srclang', 'label', 'src')),
    'map': frozenset(('name', )),
    'area': frozenset(('shape', 'coords', 'href', 'alt', 'target', 'download')),
    'br': _EMPTY_SET,
    'wbr': _EMPTY_SET,
    'details': _EMPTY_SET,
    'summary': _EMPTY_SET,
    'dfn': _EMPTY_SET,
    'dl': _EMPTY_SET,
    'dd': _EMPTY_SET,
    'dt': _EMPTY_SET,
    'ul': _EMPTY_SET,
    'ol': _EMPTY_SET,
    'li': _EMPTY_SET,
    'menu': _EMPTY_SET,
    'pre': _EMPTY_SET,
    'code': _EMPTY_SET,
    'cite': _EMPTY_SET,
    'abbr': _EMPTY_SET,
    'picture': _EMPTY_SET,
    'figure': _EMPTY_SET,
    'figcaption': _EMPTY_SET,
    'del': _CITE_ATTR,
    'ins': _CITE_ATTR,
    'samp': _EMPTY_SET,
    'small': _EMPTY_SET,
    'sup': _EMPTY_SET,
    'sub': _EMPTY_SET,
    'time': frozenset(('datetime', )),
    'var': _EMPTY_SET,
    'kbd': _EMPTY_SET,
    'address': _EMPTY_SET,
    'header': _EMPTY_SET,
    'article': _EMPTY_SET,
    'bdi': _EMPTY_SET,
    'bdo': _EMPTY_SET,
    'geolocation': _EMPTY_SET, # experimental
    'hr': _EMPTY_SET,
    'ruby': _EMPTY_SET,
    'rp': _EMPTY_SET,
    'rt': _EMPTY_SET,
    'rb': _EMPTY_SET, # deprecated
    'rtc': _EMPTY_SET, # deprecated
    'fieldset': _EMPTY_SET,
    'legend': _EMPTY_SET,
    'label': _EMPTY_SET,
    'data': frozenset(('value', )),
    'mark': _EMPTY_SET,
    'marquee': _EMPTY_SET, # deprecated
    'blink': _EMPTY_SET, # deprecated
    'nobr': _EMPTY_SET, # deprecated
    'center': _EMPTY_SET, # deprecated
    'div': _EMPTY_SET,
    'span': _EMPTY_SET,
}

_INPUT_STUFF = ('readonly', 'disabled', 'name', 'required')
_SUBMIT_STUFF = ('formaction', 'formtarget', 'formmethod', 'formenctype')

# Use allowed = { **DEFAULT_ALLOWED | FORM_TAGS } to also allow form tags.
FORM_TAGS: Final[Mapping[str, Container[str]]] = {
    'form': frozenset(('action', 'method', 'enctype', 'target')),
    'button': frozenset((*_INPUT_STUFF, 'type', 'value', *_SUBMIT_STUFF)),
    'input': frozenset((*_INPUT_STUFF, 'type', 'value', 'checked', 'switch', 'colorspace', 'alpha',
                        'autocomplete', 'accept', 'alt', 'dirname', 'min', 'max', 'minlenght',
                        'maxlength', 'pattern', 'multiple', 'placeholder', *_SUBMIT_STUFF, 'width',
                        'height', 'src')),
    'search': frozenset((*_INPUT_STUFF, 'value', 'placeholder', 'autocomplete', *_SUBMIT_STUFF)),
    'textarea': frozenset((*_INPUT_STUFF, 'dirname', 'placeholder', *_SUBMIT_STUFF)),
    'datalist': _EMPTY_SET,
    'select': frozenset((*_INPUT_STUFF, 'value', 'autocomplete', 'size')),
    'selectedcontent': _EMPTY_SET,
    'option': frozenset(('value', )),
    'optgroup': frozenset(('label', )),
    'progress': frozenset((*_INPUT_STUFF, 'value', 'max')),
    'meter': frozenset((*_INPUT_STUFF, 'value', 'min', 'max', 'low', 'high', 'optimum')),
    'output': _EMPTY_SET,
}

META_TAGS: Final[Mapping[str, Container[str]]] = {
    'meta': frozenset(('content', 'name', 'charset', 'http-equiv')),
    'title': _EMPTY_SET,
    'base': _HREF_ATTR,
}

_KNOWN_TAGS: Final[Mapping[str|None, Container[str]]] = { **DEFAULT_ALLOWED, **META_TAGS, **FORM_TAGS }

DEFAULT_UNWRAP: Final[frozenset[str]] = frozenset((
    'body', 'html', 'noscript', 'font', 'form', 'noframes',
))

DEFAULT_REL: Final[str] = 'noopener noreferrer'

_SRCSET_TAGS = frozenset(('img', 'source'))

def _has_anchestor(tagstack: list[str], anchestor_tag: str, stop_tag: str) -> bool:
    for tag in reversed(tagstack):
        if tag == stop_tag:
            return False

        if tag == anchestor_tag:
            return True

    return False

class SafeHtmlParser(HTMLParser):
    """
    If you don't want to simply process a HTML string, but want to process a larger
    file and directly write the output to a file again you can use the `SafeHtmlParser`
    class instead. The arguments of the constructor are the same as for the
    `safe_html()` function, except for the `output` parameter (`TextIO`).

    Don't forget to call the `close()` method at the end to ensure all buffered data
    is processed. The class implements the context manager protocol so you can use
    `with` for automatically calling the `close()` method.

    **Example:**

    ```
    with (open('unsafe.html', 'rt') as infp,
          open('safe.html', 'wt') as outfp,
          SafeHtmlParser(outfp) as parser):
        for line in infp:
            parser.feed(line)
    ```
    """

    __slots__ = (
        '_allow_comments',
        '_allow_data',
        '_allowed',
        '_allowed_pis',
        '_allowed_schemes',
        '_ignore',
        '_output',
        '_rel',
        '_rel_action',
        '_tag_stack',
        '_unwrap',
        '_write',
    )

    _allow_comments: bool
    _allow_data: bool
    _allowed: Mapping[str|None, Container[str]]
    _allowed_pis: Container[str]
    _allowed_schemes: Container[str]
    _ignore: int
    _output: TextIO
    _rel_action: RelAction
    _rel: str
    _tag_stack: list[str]
    _unwrap: Container[str]
    _write: Callable[[str], int]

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
        kwdefaults = HTMLParser.__init__.__kwdefaults__
        if kwdefaults is not None and 'scripting' in kwdefaults:
            super().__init__(convert_charrefs=True, scripting=scripting)
        else:
            # try to support Python >=3.5, but not tested
            if scripting:
                raise ValueError('scripting parameter is not supported on your Python version')

            super().__init__(convert_charrefs=True)

        self._output = output
        self._write = output.write
        self._ignore = 0
        self._tag_stack = []

        if isinstance(allowed, (list, set, frozenset)):
            self._allowed = {tag: _KNOWN_TAGS.get(tag, _EMPTY_SET) for tag in allowed}
            self._allowed[None] = _KNOWN_TAGS[None]
        else:
            self._allowed = allowed

        self._allowed_pis = allowed_pis
        self._allowed_schemes = allowed_schemes
        self._unwrap = unwrap
        self._rel = rel
        self._rel_action = rel_action
        self._allow_comments = allow_comments
        self._allow_data = allow_data

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tagstack = self._tag_stack

        if tagstack:
            if tag in _NOT_IN_P and 'p' in tagstack:
                while tagstack:
                    top = tagstack.pop()
                    self._handle_endtag(top)

                    if top == 'p':
                        break

            elif tag == 'dt' and _has_anchestor(tagstack, 'dd', 'dl'):
                while tagstack:
                    top = tagstack.pop()
                    self._handle_endtag(top)

                    if top == 'dd':
                        break

            elif tag == 'dd' and _has_anchestor(tagstack, 'dt', 'dl'):
                while tagstack:
                    top = tagstack.pop()
                    self._handle_endtag(top)

                    if top == 'dt':
                        break

            elif tag in _CLOSE_OPTIONAL and tag in tagstack:
                while tagstack:
                    top = tagstack.pop()
                    self._handle_endtag(top)

                    if top == tag:
                        break

        tagstack.append(tag)

        if self._ignore:
            self._ignore += 1

        elif tag in self._unwrap:
            pass

        else:
            allowed_attrs = self._allowed.get(tag)

            if allowed_attrs is None:
                self._ignore += 1
            else:
                global_allowed_attrs = self._allowed.get(None, _EMPTY_SET)
                url_attrs = _URL_ATTRS.get(tag, _EMPTY_SET)
                has_srcset = tag in _SRCSET_TAGS
                allow_data = self._allow_data

                write = self._write
                write('<')
                write(tag)

                has_rel = False
                has_href = False

                for attr_name, attr_value in attrs:
                    aname = attr_name.casefold()

                    if allow_data and aname.startswith('data-'):
                        pass
                    elif aname not in allowed_attrs and aname not in global_allowed_attrs:
                        continue
                    elif aname in url_attrs:
                        if attr_value is not None:
                            stripped = attr_value.strip()
                            try:
                                url = urlparse(stripped)
                            except ValueError:
                                continue

                            scheme = url.scheme

                            if scheme and scheme not in self._allowed_schemes:
                                continue

                            attr_value = stripped

                            if aname == 'href':
                                has_href = True

                            # TODO: allow-list for origins?

                    elif has_srcset and aname == 'srcset':
                        if attr_value is not None:
                            stripped = attr_value.strip()

                            srcset: list[str] = []

                            if stripped:
                                avalue = stripped.casefold()
                                for src in avalue.split(','):
                                    src = src.strip()
                                    items = src.split()

                                    try:
                                        url = urlparse(items[0])
                                    except ValueError:
                                        continue

                                    scheme = url.scheme
                                    if scheme and scheme not in self._allowed_schemes:
                                        continue

                                    srcset.append(src)

                            attr_value = ', '.join(srcset)

                    elif aname == 'rel' and tag == 'a':
                        has_rel = True
                        match self._rel_action:
                            case RelAction.Replace:
                                attr_value = self._rel

                            case RelAction.Append:
                                if attr_value:
                                    attr_value = f'{attr_value} {self._rel}'
                                else:
                                    attr_value = self._rel

                            case RelAction.Keep:
                                pass

                    write(' ')
                    write(attr_name)
                    if attr_value is not None:
                        write('="')
                        write(h(attr_value))
                        write('"')

                if not has_rel and tag == 'a' and self._rel_action != RelAction.Keep and has_href:
                    write(' rel="')
                    write(h(self._rel))
                    write('"')

                write('>')

        if tag in _SELF_CLOSING:
            self._tag_stack.pop()
            if self._ignore:
                self._ignore -= 1
            self.clear_cdata_mode()

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)

        if tag not in _SELF_CLOSING:
            self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        if tag in _SELF_CLOSING:
            if not self._ignore and tag not in self._unwrap:
                # Unexpected close tag!
                # Browsers interpret this as an extra void element.
                write = self._write
                write('<')
                write(tag)
                write('>')
            return

        tagstack = self._tag_stack

        if tagstack and tagstack[-1] != tag and tag in tagstack:
            while (top := tagstack.pop()) != tag:
                self._handle_endtag(top)

        if tagstack and tagstack[-1] == tag:
            tagstack.pop()
            self._handle_endtag(tag)
        else:
            if not self._ignore and tag not in self._unwrap:
                # Unexpected close tag!
                # Browsers interpret this as an extra empty element.
                write = self._write
                write('<')
                write(tag)
                write('></')
                write(tag)
                write('>')

    def _handle_endtag(self, tag: str) -> None:
        if self._ignore:
            self._ignore -= 1
            return

        if tag not in self._unwrap:
            write = self._write
            write('</')
            write(tag)
            write('>')

    def handle_data(self, data: str) -> None:
        if self._ignore:
            return

        self._write(h(data))

    def handle_pi(self, data: str) -> None:
        if self._ignore:
            return

        allowed_pis = self._allowed_pis

        if not allowed_pis:
            return

        m = NAME_match(data)

        if m is None:
            return

        tag = m[0]

        if tag in allowed_pis:
            write = self._write
            write('<?')
            write(data)
            write('>')

    def handle_comment(self, data: str) -> None:
        if self._ignore:
            return

        if self._allow_comments:
            write = self._write
            write('<!--')
            write(data)
            write('-->')

    # NOTE: The Python HTML parser can't correctly parse declarations like this:
    #
    # <!DOCTYPE HTML PUBLIC "-//IETF//DTD HTML 3.0//EN"
    # [ <!ENTITY % HTML.Recommended "INCLUDE"> ] >
    #                                        ^
    #             It stops parsing here! ----|

    def close(self) -> None:
        super().close()
        tagstack = self._tag_stack
        while tagstack:
            self._handle_endtag(tagstack.pop())

    def __enter__(self) -> Self:
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()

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
    """Remove unsafe constucts like scripts, styles, and forms form HTML.

    Does not support namespaces.

    Any `Container[str]` parameter is probably best passed as `set[str]`, because the `in` operator
    is used on it a lot.

    Args:
        html: The unsafe HTML to clean up.

        allowed: The allowed HTML tags and their allowed attributes (`Mapping[str|None, Container[str]]`).
          Common attributes that are allowed on all elements are passed via the `None` key. Instead of a
          mapping you can pass a list of tag names (`list[str]|set[str]|frozenset[str]`) and it will take
          default allowed attributes for those tags.

        allowed_pis: Allowed processing instructions. Default: `{}`

        allowed_schemes: The URL schemes that are allowed in links and embedded media. Relative (`/foo`,
          `bar.html`, `#element`) and scheme-relative (`//example.com/`) URLs are always allowed.
          Default: `{'http', 'https', 'mailto'}`

        allow_comments: Allow <!-- comments -->. Default: `False`

        allow_data: Allow `data-*` attributes. Default: `False`

        unwrap: A list of tags to unwrap. Unwrapping means that the start and end tag are ommited, but
          the content of the element is included in the output.

        rel: The value for `rel` attributes of `<a>` elements. Default: `"noopener noreferrer"`

        rel_action: Action to perform on `rel` attributes of `<a>` elements.
          - `RelAction.Keep`: keep the original value of the `rel` attribute
          - `RelAction.Replace` (default): replace the value of the `rel` attribute with the passed value
          - `RelAction.Append`: append the passed value to the value of the `rel` attribute

          If there was no `rel` attribute it is added, but only if there is a `href` attribute.

        scripting: If scripting is False (the default), the content of the noscript element
          is parsed normally; if it’s true, it’s returned as is without being parsed.
          Requires Python >=3.14.1

    Returns:
        The cleaned safe HTML.
    """

    fp = StringIO()
    parser = SafeHtmlParser(
        fp,
        allowed = allowed,
        allowed_pis = allowed_pis,
        allowed_schemes = allowed_schemes,
        allow_comments = allow_comments,
        allow_data = allow_data,
        unwrap = unwrap,
        rel = rel,
        rel_action = rel_action,
        scripting = scripting,
    )
    parser.feed(html)
    parser.close()
    return fp.getvalue()

def _parse_comma_list(arg: str) -> list[str]:
    arg = arg.strip()
    if not arg:
        return []

    return [item.strip() for item in arg.split(',')]

def _parse_allowed_tags(arg: str) -> Mapping[str|None, Container[str]]:
    allowed: dict[str|None, Container[str]] = {}

    arg = arg.strip()
    if arg:
        for item in arg.split(','):
            parts = item.split(':', 1)
            tag = parts[0]

            if len(parts) == 2:
                attrs = frozenset(parts[1].split())
            else:
                attrs = _KNOWN_TAGS.get(tag, _EMPTY_SET)

            allowed[tag or None] = attrs

    return allowed

def main() -> None:
    import argparse
    import sys

    ap = argparse.ArgumentParser()
    ap.add_argument('--rel', metavar='VALUE', default=DEFAULT_REL, help=f'[default: {DEFAULT_REL!r}]')
    ap.add_argument('--rel-action', choices=[ra.value for ra in RelAction], default='replace',
                    help='[default: replace]')
    ap.add_argument('--allowed', metavar='"TAG,TAG:ATTR ATTR...,..."', type=_parse_allowed_tags, default=DEFAULT_ALLOWED)
    ap.add_argument('--allowed-pis', metavar="TAG,...", type=_parse_comma_list, default=DEFAULT_ALLOWED_PIS)
    ap.add_argument('--allowed-schemes', metavar='http,https,mailto,...', type=_parse_comma_list, default=DEFAULT_ALLOWED_SCHEMES,
                    help=f'[default: {",".join(DEFAULT_ALLOWED_SCHEMES)}]')
    ap.add_argument('--allow-comments', action='store_true', default=False)
    ap.add_argument('--allow-data', action='store_true', default=False)
    ap.add_argument('--unwrap', metavar='TAG,TAG,...', type=_parse_comma_list, default=DEFAULT_UNWRAP)
    ap.add_argument('--scripting', action='store_true', default=False)
    ap.add_argument('-o', '--output', metavar='FILE', default=None)
    ap.add_argument('files', nargs='*', default=[])

    args = ap.parse_args()
    files: list[str] = args.files
    allowed: Mapping[str|None, Container[str]] = args.allowed
    allowed_pis: frozenset[str] = frozenset(args.allowed_pis)
    allowed_schemes: frozenset[str] = frozenset(args.allowed_schemes)
    allow_comments: bool = args.allow_comments
    allow_data: bool = args.allow_data
    unwrap: frozenset[str] = frozenset(args.unwrap)
    rel: str = args.rel
    rel_action = RelAction(args.rel_action)
    scripting: bool = args.scripting
    output: str|None = args.output

    def process_files(outfp: TextIO) -> None:
        if files:
            for filename in files:
                if filename == '-':
                    html = sys.stdin.read()
                else:
                    with open(filename, 'rt') as fp:
                        html = fp.read()

                outfp.write(
                    safe_html(
                        html,
                        allowed = allowed,
                        allowed_pis = allowed_pis,
                        allowed_schemes = allowed_schemes,
                        allow_comments = allow_comments,
                        allow_data = allow_data,
                        unwrap = unwrap,
                        rel = rel,
                        rel_action = rel_action,
                        scripting = scripting,
                    )
                )
        else:
            html = sys.stdin.read()
            outfp.write(
                safe_html(
                    html,
                    allowed = allowed,
                    allowed_pis = allowed_pis,
                    allowed_schemes = allowed_schemes,
                    allow_comments = allow_comments,
                    allow_data = allow_data,
                    unwrap = unwrap,
                    rel = rel,
                    rel_action = rel_action,
                    scripting = scripting,
                )
            )

    if output and output != '-':
        with open(output, 'wt') as outfp:
            process_files(outfp)
    else:
        process_files(sys.stdout)

if __name__ == '__main__':
    main()
