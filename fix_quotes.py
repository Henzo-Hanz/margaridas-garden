"""Fix missing quotes in api_rate_limit decorator action params."""
import re

SOURCE = "core/views.py"
content = open(SOURCE, encoding="utf-8").read()

# Replace @api_rate_limit(action=XXX) with @api_rate_limit(action='XXX')
# where XXX is any word character sequence (function name)
content = re.sub(
    r'(@api_rate_limit\(action=)(\w+)(\))',
    lambda m: m.group(1) + repr(m.group(2)) + m.group(3),
    content
)

open(SOURCE, "w", encoding="utf-8").write(content)

# Verify
cnt = content.count("@api_rate_limit(action='")
print(f"Decorators with quotes: {cnt}")
unquoted = re.findall(r'@api_rate_limit\(action=(\w+)\)', content)
if unquoted:
    print(f"STILL UNQUOTED: {unquoted}")
else:
    print("All decorators properly quoted!")
