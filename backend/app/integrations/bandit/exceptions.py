class BanditError(Exception):

    code = "BANDIT_ERROR"


class BanditExecutionError(BanditError):

    code = "BANDIT_EXECUTION_ERROR"


class BanditTimeoutError(BanditError):

    code = "BANDIT_TIMEOUT"


class BanditOutputError(BanditError):

    code = "BANDIT_INVALID_OUTPUT"


class BanditWorkspaceError(BanditError):

    code = "BANDIT_WORKSPACE_ERROR"