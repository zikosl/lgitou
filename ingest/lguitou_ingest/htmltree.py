"""A very small DOM on top of html.parser, enough to read Telegram pages."""

from collections.abc import Iterator
from html.parser import HTMLParser

VOID = frozenset(
    {
        "area", "base", "br", "col", "embed", "hr", "img",
        "input", "link", "meta", "source", "track", "wbr",
    }
)
MAX_DEPTH = 200


class TreeTooDeep(ValueError):
    pass


class Node:
    def __init__(self, tag: str, attrs: list[tuple[str, str | None]]):
        self.tag = tag
        self.attrs = {name: value or "" for name, value in attrs}
        self.classes = frozenset(self.attrs.get("class", "").split())
        self.children: list["Node | str"] = []


class _Builder(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("#root", [])
        self._stack = [self.root]

    def handle_starttag(self, tag, attrs):
        node = Node(tag, attrs)
        self._stack[-1].children.append(node)
        if tag not in VOID:
            if len(self._stack) >= MAX_DEPTH:
                raise TreeTooDeep(f"more than {MAX_DEPTH} nested elements")
            self._stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self._stack[-1].children.append(Node(tag, attrs))

    def handle_endtag(self, tag):
        # Close up to the nearest matching element; ignore stray end tags.
        for index in range(len(self._stack) - 1, 0, -1):
            if self._stack[index].tag == tag:
                del self._stack[index:]
                return

    def handle_data(self, data):
        self._stack[-1].children.append(data)


def parse_tree(html: str) -> Node:
    builder = _Builder()
    builder.feed(html)
    builder.close()
    return builder.root


def walk(node: Node, skip: frozenset[str] = frozenset()) -> Iterator[Node]:
    """Yield descendant elements in document order, pruning ``skip`` classes."""
    stack = [child for child in reversed(node.children) if isinstance(child, Node)]
    while stack:
        current = stack.pop()
        if current.classes & skip:
            continue
        yield current
        stack.extend(c for c in reversed(current.children) if isinstance(c, Node))


def outermost(node: Node, cls: str, skip: frozenset[str] = frozenset()) -> list[Node]:
    """Descendants having ``cls`` that are not inside another such element."""
    found = []
    stack = [child for child in reversed(node.children) if isinstance(child, Node)]
    while stack:
        current = stack.pop()
        if current.classes & skip:
            continue
        if cls in current.classes:
            found.append(current)
            continue
        stack.extend(c for c in reversed(current.children) if isinstance(c, Node))
    return found


def text_of(node: Node, skip: frozenset[str] = frozenset()) -> str:
    """Visible text of an element; <br> becomes a new line."""
    parts: list[str] = []
    stack: list[Node | str] = list(reversed(node.children))
    while stack:
        item = stack.pop()
        if isinstance(item, str):
            parts.append(item)
        elif item.classes & skip:
            continue
        elif item.tag == "br":
            parts.append("\n")
        else:
            stack.extend(reversed(item.children))
    return "".join(parts)
