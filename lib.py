from typing import Protocol

class Result[T](Protocol):
    @classmethod
    def ok(cls, val: T) -> Ok[T]:
        return Ok(val)

    @classmethod
    def err(cls, msg: str) -> Err[T]:
        return Err(msg)

    def is_ok(self) -> bool: return False
    def is_err(self) -> bool: return False
    def val(self) -> T:
        """Attempts to return the value contained within.

        Returns:
            The value contained within.

        Raises:
            TypeError: If you tried to extract a value from an <code>Error</code>.
        """
        raise TypeError(f"Tried to get a value from an <code>Error</code>! Message: \"{self.msg()}\"")
    def msg(self) -> str:
        """Attempts to return the error message contained within.

        Returns:
            The error message contained within.

        Raises:
            TypeError: If you tried to extract an error message from an <code>Ok</code>.
        """
        raise TypeError(f"Tried to get an error message from an <code>Ok</code>! Value: \"{self.val()}\"")

class Ok[T](Result[T]):
    def __init__(self, value: T):
        self.value = value

    def is_ok(self): return True
    def val(self) -> T: return self.value

class Err[T](Result[T]):
    def __init__(self, message: str):
        self.message = message

    def is_err(self): return True
    def msg(self): return self.message

class Variable():
    def __init__(self, index: int, size: int):
        self.index = index
        self.size = size

def isint(string: str, base: int = 10) -> bool:
    try:
        int(string, base)
        return True
    except ValueError:
        return False
