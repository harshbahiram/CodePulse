class PythonParserError(Exception):

    code = "PYTHON_PARSER_ERROR"

    def __init__(
        self,
        message: str,
        line_number: int | None = None,
        column: int | None = None
    ):

        super().__init__(message)

        self.line_number = line_number

        self.column = column


class PythonSyntaxError(PythonParserError):

    code = "PYTHON_SYNTAX_ERROR"


class PythonSourceLimitError(PythonParserError):

    code = "PYTHON_SOURCE_LIMIT"


class PythonASTLimitError(PythonParserError):

    code = "PYTHON_AST_LIMIT"


class InvalidPythonSourceError(PythonParserError):

    code = "INVALID_PYTHON_SOURCE"