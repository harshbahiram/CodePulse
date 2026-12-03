class OSVError(Exception):
    code = "OSV_ERROR"


class OSVConnectionError(OSVError):
    code = "OSV_CONNECTION_ERROR"


class OSVTimeoutError(OSVError):
    code = "OSV_TIMEOUT"


class OSVResponseError(OSVError):
    code = "OSV_INVALID_RESPONSE"


class OSVRateLimitError(OSVError):
    code = "OSV_RATE_LIMIT"


class OSVLimitError(OSVError):
    code = "OSV_LIMIT_REACHED"