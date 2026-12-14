"""Small parser for the restricted Lua table literals emitted by LJD.

LJD turns a KR atlas index into:

    return {
        frame_name = {
            a_name = "atlas-1.png",
            size = { 303, 282 },
            trim = { 0, 0, 0, 0 },
            f_quad = { 6, 280, 303, 282 },
            alias = { "other_frame" }
        },
        ...
    }

This parser handles that subset (tables, arrays, numbers, strings, booleans,
nil, comments) without executing the Lua source. It is deliberately not a
general Lua interpreter.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any


class LuaTableError(ValueError):
    pass


@dataclass
class _Parser:
    text: str
    pos: int = 0

    def parse(self) -> Any:
        self._skip()
        if re.match(r"return\b", self.text[self.pos :]):
            self.pos += len("return")
        value = self._value()
        self._skip()
        if self.pos != len(self.text):
            raise LuaTableError(f"trailing data at offset {self.pos}")
        return value

    def _peek(self) -> str:
        return self.text[self.pos] if self.pos < len(self.text) else ""

    def _skip(self) -> None:
        while self.pos < len(self.text):
            c = self.text[self.pos]
            if c.isspace():
                self.pos += 1
                continue
            if self.text.startswith("--[[", self.pos):
                end = self.text.find("]]", self.pos + 4)
                self.pos = len(self.text) if end < 0 else end + 2
                continue
            if self.text.startswith("--", self.pos):
                end = self.text.find("\n", self.pos + 2)
                self.pos = len(self.text) if end < 0 else end + 1
                continue
            break

    def _expect(self, s: str) -> None:
        self._skip()
        if not self.text.startswith(s, self.pos):
            raise LuaTableError(f"expected {s!r} at offset {self.pos}")
        self.pos += len(s)

    def _value(self) -> Any:
        self._skip()
        c = self._peek()
        if c == "{":
            return self._table()
        if c in ('"', "'"):
            return self._string()
        if c == "-" or c.isdigit():
            return self._number()
        for word, val in (("true", True), ("false", False), ("nil", None)):
            if re.match(rf"{word}\b", self.text[self.pos :]):
                self.pos += len(word)
                return val
        raise LuaTableError(f"unexpected value at offset {self.pos}: {self.text[self.pos:self.pos+30]!r}")

    def _table(self) -> Any:
        self._expect("{")
        array: list[Any] = []
        mapping: dict[Any, Any] = {}
        while True:
            self._skip()
            if self._peek() == "}":
                self.pos += 1
                break

            if self._peek() == "[":
                self.pos += 1
                key = self._value()
                self._expect("]")
                self._expect("=")
                mapping[key] = self._value()
            else:
                start = self.pos
                key_match = re.match(r"[A-Za-z_][A-Za-z0-9_]*", self.text[self.pos :])
                if key_match:
                    key = key_match.group(0)
                    self.pos += len(key)
                    self._skip()
                    if self._peek() == "=":
                        self.pos += 1
                        mapping[key] = self._value()
                    else:
                        # It was a bare array value (e.g. true/false are handled above).
                        self.pos = start
                        array.append(self._value())
                else:
                    array.append(self._value())

            self._skip()
            if self._peek() == ",":
                self.pos += 1
                continue
            if self._peek() == "}":
                continue
            raise LuaTableError(f"expected ',' or '}}' at offset {self.pos}")

        if mapping and array:
            for i, v in enumerate(array, 1):
                mapping[i] = v
            return mapping
        if mapping:
            return mapping
        return array

    def _string(self) -> str:
        quote = self.text[self.pos]
        self.pos += 1
        parts: list[str] = []
        escapes = {
            "n": "\n", "t": "\t", "r": "\r", "b": "\b", "f": "\f",
            "v": "\v", "\\": "\\", '"': '"', "'": "'", "0": "\0",
        }
        while self.pos < len(self.text):
            c = self.text[self.pos]
            self.pos += 1
            if c == quote:
                return "".join(parts)
            if c != "\\":
                parts.append(c)
                continue
            if self.pos >= len(self.text):
                break
            e = self.text[self.pos]
            self.pos += 1
            if e in escapes:
                parts.append(escapes[e])
            elif e == "x":
                hex_digits = self.text[self.pos : self.pos + 2]
                self.pos += 2
                parts.append(chr(int(hex_digits, 16)))
            elif e == "u":
                if self._peek() == "{":
                    self.pos += 1
                    end = self.text.find("}", self.pos)
                    code = self.text[self.pos:end]
                    self.pos = end + 1
                    parts.append(chr(int(code, 16)))
                else:
                    code = self.text[self.pos : self.pos + 4]
                    self.pos += 4
                    parts.append(chr(int(code, 16)))
            elif e.isdigit():
                digits = e
                while self.pos < len(self.text) and self.text[self.pos].isdigit() and len(digits) < 3:
                    digits += self.text[self.pos]
                    self.pos += 1
                parts.append(chr(int(digits, 10)))
            else:
                parts.append(e)
        raise LuaTableError("unterminated string")

    def _number(self) -> int | float:
        match = re.match(r"-?0x[0-9A-Fa-f]+|-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?", self.text[self.pos :])
        if not match:
            raise LuaTableError(f"invalid number at offset {self.pos}")
        raw = match.group(0)
        self.pos += len(raw)
        if raw.lower().startswith(("0x", "-0x")):
            return int(raw, 16)
        if "." in raw or "e" in raw.lower():
            return float(raw)
        return int(raw)


def parse_lua_table(text: str) -> Any:
    return _Parser(text).parse()
