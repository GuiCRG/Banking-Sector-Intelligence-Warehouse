import sys
from datetime import datetime
from loguru import logger

def setup_logging(level="DEBUG"):
    logger.remove()

    # 1. Sink do TERMINAL (Com cores <level>)
    console_format = (
        "<level>[{time:HH:mm:ss}] {level: <8} - {name} | function : {function} | line {line} |  Message: {message}</level>"
    )
    logger.add(
        sys.stdout,
        level=level,
        format=console_format,
        colorize=True,
        enqueue=True
    )

    # Generates format like: "app_logs_2026-09-12_22-49-16.txt"
    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    filename = f"src/logs/banking_platform_intelligence_{timestamp}.txt"

    # 2. Sink do ARQUIVO TXT
    file_format = (
        "[{time:YYYY-MM-DD HH:mm:ss}] | {level: <8} | {name}:{function}:{line} - {message}"
    )
    logger.add(
        filename,
        rotation="10 MB",
        retention="7 days",
        compression="zip",
        level=level,
        format=file_format,
        encoding="utf-8",
        enqueue=True,
        backtrace=False

    )

if __name__ == "__main__":
    setup_logging(level="DEBUG")

    logger.info("Testando criacao de log com data e hora no nome do arquivo.")