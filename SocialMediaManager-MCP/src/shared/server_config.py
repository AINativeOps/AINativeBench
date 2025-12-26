"""Shared utilities for A2A servers.

This module provides common functionality for port detection and
environment file management.
"""

import socket
from pathlib import Path


def is_port_available(port: int) -> bool:
    """Check if a port is available.
    
    Args:
        port: The port number to check
    
    Returns:
        True if port is available, False otherwise
    """
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(('', port))
            return True
    except OSError:
        return False


def find_free_port(start_port: int = 10001, max_attempts: int = 100, step: int = 1) -> int:
    """Find an available port starting from start_port.
    
    Args:
        start_port: The port to start searching from
        max_attempts: Maximum number of ports to try
        step: Step size for port search (default: 1, can be random for distribution)
    
    Returns:
        An available port number
    
    Raises:
        RuntimeError: If no free port found within max_attempts
    """
    for i in range(max_attempts):
        port = start_port + (i * step)
        if is_port_available(port):
            return port
    raise RuntimeError(
        f"Could not find a free port starting from {start_port} "
        f"with step {step} in {max_attempts} attempts"
    )


def update_env_file(env_key: str, env_value: str) -> None:
    """Update or add an environment variable in .env file.
    
    Args:
        env_key: The environment variable key (e.g., 'LEAD_SCORER_URL')
        env_value: The value to set (e.g., 'http://localhost:10001')
    """
    # Find project root (where .env file is located)
    # Navigate up from: server_config.py -> shared -> src -> project_root
    current_file = Path(__file__)
    project_root = current_file.parent.parent.parent
    env_file = project_root / ".env"
    
    if not env_file.exists():
        # Create .env from .env.example if it doesn't exist
        env_example = project_root / ".env.example"
        if env_example.exists():
            env_file.write_text(env_example.read_text())
        else:
            # Create minimal .env file
            env_file.write_text(f"{env_key}={env_value}\n")
            print(f"✅ Created .env file with {env_key}={env_value}")
            return
    
    # Read current .env content
    env_content = env_file.read_text()
    lines = env_content.split('\n')
    
    # Update or add the environment variable
    found = False
    new_lines = []
    for line in lines:
        if line.startswith(f'{env_key}='):
            new_lines.append(f'{env_key}={env_value}')
            found = True
        else:
            new_lines.append(line)
    
    if not found:
        # Add the variable if not found
        new_lines.append(f'{env_key}={env_value}')
    
    # Write back to .env
    env_file.write_text('\n'.join(new_lines))
    print(f"✅ Updated .env file: {env_key}={env_value}")


def construct_server_url(host: str, port: int, host_override: str = None) -> str:
    """Construct the server URL, respecting HOST_OVERRIDE if set.
    
    Args:
        host: The host address (e.g., 'localhost')
        port: The port number
        host_override: Optional override URL (e.g., for containers)
    
    Returns:
        The constructed URL
    """
    if host_override:
        return host_override
    return f'http://{host}:{port}'


def read_env_value(env_key: str, default: str = None) -> str:
    """Read an environment variable from .env file.
    
    Args:
        env_key: The environment variable key
        default: Default value if key not found
    
    Returns:
        The value or default
    """
    current_file = Path(__file__)
    project_root = current_file.parent.parent.parent
    env_file = project_root / ".env"
    
    if not env_file.exists():
        return default
    
    env_content = env_file.read_text()
    for line in env_content.split('\n'):
        if line.startswith(f'{env_key}='):
            return line.split('=', 1)[1].strip()
    
    return default
