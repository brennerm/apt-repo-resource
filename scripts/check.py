#!/usr/bin/env python3

import contextlib
import json
import os
import sys
import logging
import requests 
import apt_repo
import packaging.version
from typing import Any

# Robust logging configuration
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
    stream=sys.stderr
)
logger = logging.getLogger("apt-checker")

stdout_fd = sys.stdout.fileno()

# Redirect stdout to stderr for the processing block
with contextlib.redirect_stdout(sys.stderr):
    try:
        raw_input = sys.stdin.read()
        if not raw_input:
            raise ValueError("No input received via stdin")
        
        config: dict[str, Any] = json.loads(raw_input)

        repos = config['source']['repositories']
        package_name = config['source']['package']
    except (KeyError, ValueError, json.JSONDecodeError) as e:
        logger.error(f"Configuration error: {e}")
        sys.exit(1)

    # Simplified dictionary access for 3.14
    version = config.get('version', {}).get('id')

    try:
        logger.info(f"Checking updates for: {package_name}")
        
        sources = apt_repo.APTSources(
            [apt_repo.APTRepository.from_sources_list_entry(repo) for repo in repos]
        )
        
        pkgs = sources[package_name]
        
        # Python 3.14's faster interpreter speeds up this version parsing loop
        pkg_versions = sorted(
            [pkg.version for pkg in pkgs],
            key=lambda el: packaging.version.parse(el)
        )

        if not pkg_versions:
            logger.warning(f"No versions found for package: {package_name}")
            new_versions = []
        elif version not in pkg_versions:
            logger.info(f"Version {version} not found. Defaulting to latest available.")
            new_versions = pkg_versions[-1:]
        else:
            # Return everything from the current version upwards
            index = pkg_versions.index(version)
            new_versions = pkg_versions[index:]

        logger.info(f"Found {len(new_versions)} applicable versions.")

    except Exception as e:
        logger.error(f"Error resolving versions: {e}", exc_info=True)
        sys.exit(1)

    # Construct response and write to original stdout
    response = [{'id': v} for v in new_versions]
    os.write(stdout_fd, json.dumps(response).encode('utf-8'))
