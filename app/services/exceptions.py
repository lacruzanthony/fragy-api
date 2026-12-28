class RecognitionError(Exception):
    pass

class ImageUnreadableError(RecognitionError):
    pass

class PerfumeNotFoundError(RecognitionError):
    pass

class SessionNotFoundError(RecognitionError):
    pass

class ServiceError(RecognitionError):
    pass
