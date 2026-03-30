from easy_logging import setup_logger

logger = setup_logger(
    name="app",
    log_level="WARNING",
    log_to_file=True,
)
