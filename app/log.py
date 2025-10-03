import logging
import sys
from pythonjsonlogger import jsonlogger
from contextlib import contextmanager
from typing import Optional, Dict, Any
import time

# Global context for tracking span/sentence IDs
_log_context: Dict[str, Any] = {}

def setup_logging(log_level: str = "INFO"):
    """Setup JSON structured logging"""
    logger = logging.getLogger("kurdish_tts_pipeline")
    if logger.handlers:
        return logger

    logger.setLevel(getattr(logging, log_level.upper()))
    handler = logging.StreamHandler(sys.stdout)

    # JSON formatter with custom fields
    formatter = jsonlogger.JsonFormatter(
        '%(asctime)s %(levelname)s %(name)s %(message)s',
        timestamp=True
    )
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    logger.propagate = False

    return logger

def set_context(**kwargs):
    """Set logging context (span_id, sentence_id, etc.)"""
    global _log_context
    _log_context.update(kwargs)

def clear_context(*keys):
    """Clear specific context keys"""
    global _log_context
    for key in keys:
        _log_context.pop(key, None)

def get_logger():
    """Get logger with current context"""
    logger = logging.getLogger("kurdish_tts_pipeline")

    # Create adapter that adds context to all log calls
    class ContextAdapter(logging.LoggerAdapter):
        def process(self, msg, kwargs):
            # Merge global context with any extra passed in
            extra = kwargs.get('extra', {})
            extra.update(_log_context)
            kwargs['extra'] = extra
            return msg, kwargs

    return ContextAdapter(logger, {})

@contextmanager
def log_step(step_name: str, logger=None, **extra_fields):
    """Context manager for timing and logging a processing step"""
    if logger is None:
        logger = get_logger()

    start_time = time.time()
    logger.info(f"{step_name} started", extra={'step': step_name, **extra_fields})

    try:
        yield
    except Exception as e:
        duration = time.time() - start_time
        logger.error(
            f"{step_name} failed: {e}",
            extra={'step': step_name, 'duration_s': duration, 'error': str(e), **extra_fields}
        )
        raise
    else:
        duration = time.time() - start_time
        logger.info(
            f"{step_name} completed",
            extra={'step': step_name, 'duration_s': duration, **extra_fields}
        )

@contextmanager
def timed_operation(operation_name: str, logger=None):
    """Context manager that returns timing information"""
    if logger is None:
        logger = get_logger()

    start_time = time.time()
    result = {'start': start_time, 'operation': operation_name}

    try:
        yield result
    finally:
        result['end'] = time.time()
        result['duration_s'] = result['end'] - result['start']
