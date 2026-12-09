# ChangeLog

# 1.1.0 - 2026-12-10

- Support allow-list for processing instructions: `allow_pis`
- Optionally allow comments: `allow_comments`

# 1.0.4 - 2026-12-08

- Correctly handle attributes with no value. I.e. don't convert
  `<input type="checkbox" checked>` to `<input type="checkbox" checked="">`.
- Documentation fixes.

# 1.0.3 - 2026-12-08

- Correctly handle URL-attributes of not normally allowed tags when the tags are
  allowed via passing a `list` or `set` to `allowed`.
- Documentation fixes.
- Also run type checking on tests.
- Support old Python versions where the `HTMLParser` has no `scripting`
  parameter.

# 1.0.2 - 2026-12-07

Documentation fixes.

# 1.0.1 - 2026-12-07

Allow more tags per default.

# 1.0.0 - 2026-12-07

Initial release.
