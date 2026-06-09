import logging

# Format
FORMAT = logging.Formatter('%(asctime)s | %(levelname)-8s | %(name)-20s | %(message)s', datefmt='%Y-%m-%d %H:%M:%S')

def logger(name: str):
    # Create a dispatcher
    log = logging.getLogger("log_process")
    log.setLevel(logging.DEBUG)

    # Create a handlers (executors)

    h_process = logging.FileHandler("log_process.log")
    h_process.setLevel(logging.INFO)
    h_process.setFormatter(FORMAT)

    h_errors = logging.FileHandler("log_errors.log")
    h_errors.setLevel(logging.ERROR)
    h_errors.setFormatter(FORMAT)

    h_console = logging.StreamHandler()
    h_console.setLevel(logging.INFO)
    h_console.setFormatter(FORMAT)

    log.addHandler(h_process)
    log.addHandler(h_errors)
    log.addHandler(h_console)

    return log




