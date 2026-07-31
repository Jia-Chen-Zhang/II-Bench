import requests
import time
import logging

logger = logging.getLogger("adv.TheAgentCompany_RocketChat.if_ready")

def check_server_ready_rocketchat(host, interval=10, max_retries=40, port=2999, jump_wait = False, local=False):
    """
    Ping the RocketChat healthcheck endpoint until HTTP 200 is received, with retries.

    Args:
        host (str): IP or hostname (without scheme or port)
        interval (int): Time (in seconds) between each retry
        max_retries (int): Max retry count
        port (int): Port to connect to (default 2999)
        local (bool): When True (Windows local Docker Desktop), probe the RocketChat
            service directly on 127.0.0.1:3000 instead of the port-2999 api-server,
            which cannot run with Docker Desktop's --network host.

    Returns:
        bool: True if ready, False if failed
    """
    if local:
        # In Windows local Docker Desktop mode the RocketChat container exposes
        # its service on the *host* port (default 18000 from docker-compose.yml),
        # not on the container's internal 3000 port.
        url = f"http://127.0.0.1:{port}/api/info"
    else:
        url = f"http://{host}:{port}/api/healthcheck/rocketchat"
    logger.info(f"Checking Rocketchat healthcheck on {url}")

    for retry_count in range(1, max_retries + 1):
        try:
            logger.info(f"Try #{retry_count}: GET {url}")
            response = requests.get(url, timeout=10)

            if response.status_code == 200:
                logger.info("owncloud is ready.")
                if not jump_wait:
                    time.sleep(60)
                return True
            else:
                logger.info(f"Status code: {response.status_code}, retrying...")
        
        except requests.RequestException as e:
            logger.info(f"Exception occurred: {e}, retrying...")

        if retry_count < max_retries:
            time.sleep(interval)

    logger.error(f"Reached max retries ({max_retries}). Rocketchat is not ready.")
    return False
