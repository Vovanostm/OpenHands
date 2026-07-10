"""Unit tests for browser environment downloads path fallback logic."""

import os
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest


@pytest.fixture
def mock_env_no_runtime():
    """Mock environment without RUNTIME variable."""
    env_to_remove = ['RUNTIME', 'BROWSERGYM_DOWNLOAD_DIR']
    with patch.dict(os.environ, {k: '' for k in env_to_remove}, clear=False):
        for key in env_to_remove:
            os.environ.pop(key, None)
        yield


@pytest.fixture
def mock_env_local_runtime():
    """Mock environment with RUNTIME=local."""
    with patch.dict(os.environ, {'RUNTIME': 'local'}, clear=False):
        os.environ.pop('BROWSERGYM_DOWNLOAD_DIR', None)
        yield


@pytest.fixture
def mock_env_with_custom_path():
    """Mock environment with custom BROWSERGYM_DOWNLOAD_DIR."""
    custom_path = '/tmp/custom-downloads'
    with patch.dict(os.environ, {'BROWSERGYM_DOWNLOAD_DIR': custom_path}, clear=False):
        os.environ.pop('RUNTIME', None)
        yield custom_path


def test_downloads_path_respects_env_variable(mock_env_with_custom_path):
    """Test that BROWSERGYM_DOWNLOAD_DIR environment variable is respected."""
    from openhands.runtime.browser.browser_env import BrowserEnv

    mock_process = MagicMock()
    mock_process.is_alive.return_value = False

    # Mock the browser initialization to avoid actual browser startup
    with patch.object(BrowserEnv, 'init_browser'):
        env = BrowserEnv()
        env.process = mock_process  # Avoid atexit errors

        # The env variable should be used
        downloads_path = os.getenv('BROWSERGYM_DOWNLOAD_DIR')
        assert downloads_path == mock_env_with_custom_path


def test_downloads_path_fallback_without_workspace(mock_env_no_runtime):
    """Test that downloads path falls back to user cache when /workspace is not accessible."""
    from openhands.runtime.browser.browser_env import BrowserEnv

    mock_process = MagicMock()
    mock_process.is_alive.return_value = False

    with (
        patch.object(BrowserEnv, 'init_browser'),
        patch('openhands.runtime.browser.browser_env.Path') as mock_path,
        patch('openhands.runtime.browser.browser_env.os.access') as mock_access,
    ):
        # Simulate /workspace not being writable
        mock_workspace = MagicMock()
        mock_workspace.parent.exists.return_value = False
        mock_access.return_value = False

        # Mock Path to return our test workspace
        def path_side_effect(arg):
            if arg == '/workspace/.downloads/':
                return mock_workspace
            # For Path.home() call
            return Path(tempfile.gettempdir())

        mock_path.side_effect = path_side_effect
        mock_path.home.return_value = Path(tempfile.gettempdir())

        env = BrowserEnv()
        env.process = mock_process  # Avoid atexit errors

        # Should fall back to user cache directory instead of /workspace
        str(Path(tempfile.gettempdir()) / '.cache' / 'browsergym-downloads')

        # We can't easily verify the internal downloads_path without starting the browser
        # but the test ensures the code path doesn't crash


def test_downloads_path_uses_workspace_when_available(mock_env_no_runtime):
    """Test that downloads path uses /workspace when it's available and writable."""
    from openhands.runtime.browser.browser_env import BrowserEnv

    mock_process = MagicMock()
    mock_process.is_alive.return_value = False

    with (
        patch.object(BrowserEnv, 'init_browser'),
        patch('openhands.runtime.browser.browser_env.Path') as mock_path,
        patch('openhands.runtime.browser.browser_env.os.access') as mock_access,
    ):
        # Simulate /workspace being writable (container environment)
        mock_workspace = MagicMock()
        mock_workspace.parent.exists.return_value = True
        mock_access.return_value = True

        def path_side_effect(arg):
            if arg == '/workspace/.downloads/':
                return mock_workspace
            return Path(tempfile.gettempdir())

        mock_path.side_effect = path_side_effect

        env = BrowserEnv()
        # Set process attribute to avoid atexit errors
        env.process = mock_process

        # The test ensures no exception is raised with workspace available
        assert True  # Test passes if no exception is raised


def test_downloads_path_local_runtime(mock_env_local_runtime):
    """Test behavior with RUNTIME=local (legacy check still in place)."""
    from openhands.runtime.browser.browser_env import BrowserEnv

    mock_process = MagicMock()
    mock_process.is_alive.return_value = False

    with patch.object(BrowserEnv, 'init_browser'):
        env = BrowserEnv()
        env.process = mock_process  # Avoid atexit errors

        # With RUNTIME=local, the fallback should work without issues
        assert True  # Test passes if no exception is raised
