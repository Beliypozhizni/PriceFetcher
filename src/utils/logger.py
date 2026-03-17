from easy_logging import setup_logger

logger = setup_logger(
    name="app",
    log_level="INFO",
    log_to_file=True,
)
