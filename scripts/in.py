#!/usr/bin/env python3

import contextlib
import json
import os
import sys
import logging
import requests
import apt_repo
from typing import Any

# Configure robust logging to stderr
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
    stream=sys.stderr
)
logger = logging.getLogger("deb-fetcher")

stdout_fd = sys.stdout.fileno()

with contextlib.redirect_stdout(sys.stderr):
    if len(sys.argv) < 2:
        logger.error("Missing destination directory argument")
        sys.exit(1)

    dest = sys.argv[1]
    
    try:
        input_data = sys.stdin.read()
        if not input_data:
            raise ValueError("Empty input from stdin")
        config: dict[str, Any] = json.loads(input_data)
        
        repos = config['source']['repositories']
        package = config['source']['package']
        # Simplified dictionary access optimized in 3.14
        version = config.get('version', {}).get('id')
        
        if not all([repos, package, version]):
            raise KeyError("One or more required config fields are missing")

    except (KeyError, ValueError, json.JSONDecodeError) as e:
        logger.error(f"Configuration error: {e}")
        sys.exit(1)

    logger.info(f"Processing package: {package} (version: {version})")

    try:
        # Metadata file creation using improved 3.14 iteration speed
        for name, value in [('package', package), ('version', version)]:
            with open(os.path.join(dest, name), 'w') as f:
                f.write(value)
        
        if config.get('params', {}).get('download_deb'):
            logger.info("Resolving package URL...")
            sources = apt_repo.APTSources(
                [apt_repo.APTRepository.from_sources_list_entry(repo) for repo in repos]
            )
            url = sources.get_package_url(package, version)
            filename = url.split('/')[-1]
            save_path = os.path.join(dest, filename)

            logger.info(f"Downloading from: {url}")
            # Request streaming remains the best practice for memory safety
            with requests.get(url, stream=True, timeout=30) as r:
                r.raise_for_status()
                
                if size := r.headers.get('content-length'):
                    logger.info(f"File size: {int(size) / 1024 / 1024:.2f} MB")

                with open(save_path, 'wb') as f:
                    for chunk in r.iter_content(chunk_size=65536):
                        f.write(chunk)
            
            logger.info(f"Successfully saved to {save_path}")
            with open(os.path.join(dest, 'filename'), 'w') as f:
                f.write(filename)

    except requests.exceptions.RequestException as e:
        logger.error(f"Network error during download: {e}")
        sys.exit(1)
    except Exception as e:
        # 3.14 provides better traceback pinpointing for nested expressions
        logger.error(f"Unexpected error: {e}", exc_info=True)
        sys.exit(1)

    # Final JSON response to original stdout
    response_data = {
        'version': config['version'],
        'metadata': []
    }
    os.write(stdout_fd, json.dumps(response_data).encode('utf-8'))
