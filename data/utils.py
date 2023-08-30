import functools
import time
from typing import Callable


def retry(*exceptions: Exception,
          total: int = 3,
          initial_wait: float = 1.0,
          backoff_factor: float = 2.0) -> Callable:
    """Catch specific exceptions and run the function repeatedly

    Args:
        total (int, optional): max number of retries. Defaults to 3.
        initial_wait (float, optional): How long(seconds) to wait to start the 
            first retry after catching the exception. Defaults to 1.0.
        backoff_factor (float, optional): The base of the exponential function,
            wait_time = initial_wait * backoff_factor^2. Defaults to 2.0.

    Returns:
        Callable: decorated function
    """
    def retry_decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            delay = initial_wait
            for _ in range(total+1):
                try:
                    return func(*args, **kwargs)
                except exceptions:
                    time.sleep(delay)
                    delay *= backoff_factor
            raise Exception(f"{func.__name__} failed!")
        return wrapper
    return retry_decorator
