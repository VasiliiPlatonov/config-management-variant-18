"""Translate the variant 18 configuration language to XML."""

import re
from copy import deepcopy
from pathlib import Path
from xml.etree import ElementTree as ET

from lark import Lark, Transformer, UnexpectedInput, v_args
from lark.exceptions import VisitError


PARSER = Lark.open(
    str(Path(__file__).with_name("config.lark")), parser="earley"
)
INVALID_XML_CHAR = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")


class TranslationError(ValueError):
    """A diagnostic suitable for the command line."""


def fail_at(token, message):
    """Raise an error at the token's source position."""
    position = f"Строка {token.line}, столбец {token.column}."
    raise TranslationError(f"{position} {message}")


@v_args(inline=True)
class XmlBuilder(Transformer):
    """Build XML nodes and resolve constants in source order."""

    def __init__(self):
        self.constants = {}
        super().__init__()

    def start(self, *values):
        """Wrap top-level values in a single XML root."""
        root = ET.Element("config")
        root.extend(value for value in values if value is not None)
        return root

    def declaration(self, name, value):
        """Declare a constant without emitting an XML node."""
        if name in self.constants:
            fail_at(name, f"Константа {name!r} уже объявлена.")
        self.constants[name] = value

    def reference(self, name):
        """Expand a previously declared constant by value."""
        if name not in self.constants:
            fail_at(name, f"Константа {name!r} не объявлена.")
        return deepcopy(self.constants[name])

    def number(self, token):
        """Preserve the spelling and precision of a number."""
        node = ET.Element("number")
        node.text = str(token)
        return node

    def string(self, token):
        """Remove quotes and reject characters forbidden in XML 1.0."""
        node = ET.Element("string")
        node.text = token[1:-1]
        if INVALID_XML_CHAR.search(node.text):
            fail_at(token, "Строка содержит недопустимый символ XML.")
        return node

    def array(self, *values):
        """Preserve the order of array items."""
        node = ET.Element("array")
        node.extend(values)
        return node

    def dictionary(self, *entries):
        """Preserve dictionary entries in source order."""
        node = ET.Element("dictionary")
        node.extend(entries)
        return node

    def entry(self, name, value):
        """Attach a dictionary key to its value."""
        node = ET.Element("entry", name=str(name))
        node.append(value)
        return node


def syntax_error(error, source):
    """Format the offending position, including the end of input."""
    if error.pos_in_stream < 0:
        line = source.count("\n") + 1
        column = len(source.rsplit("\n", 1)[-1]) + 1
        return f"Строка {line}, столбец {column}. Неожиданный конец файла."
    char = source[error.pos_in_stream]
    return (
        f"Строка {error.line}, столбец {error.column}. "
        f"Неожиданный символ {char!r}.\n{error.get_context(source).rstrip()}"
    )


def translate(source):
    """Parse configuration text and return an XML document as text."""
    try:
        root = XmlBuilder().transform(PARSER.parse(source))
    except UnexpectedInput as error:
        raise TranslationError(syntax_error(error, source)) from None
    except VisitError as error:
        if isinstance(error.orig_exc, TranslationError):
            raise error.orig_exc from None
        raise
    ET.indent(root)
    return ET.tostring(
        root, encoding="utf-8", xml_declaration=True
    ).decode("utf-8")
