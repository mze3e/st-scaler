# Overview

This is a custom Streamlit component that provides automatic user load balancing with configurable server endpoints and traffic redirection. The component tracks concurrent active users in real-time using session-based tracking and automatically redirects users to alternative servers when capacity limits are reached. It's designed as a pip-installable package that integrates seamlessly with existing Streamlit applications.

# User Preferences

Preferred communication style: Simple, everyday language.

# System Architecture

## Component Architecture
The system follows a modular component-based architecture with clear separation of concerns:

- **Main Component Interface** (`component.py`): Provides the primary Streamlit component interface with global singleton patterns for user tracking and configuration management
- **User Tracking System** (`user_tracker.py`): Thread-safe user session management with automatic cleanup of inactive sessions using background threading
- **Configuration Management** (`config_loader.py`): TOML-based configuration loading with file caching and automatic reloading based on file modification timestamps
- **Frontend Components**: HTML/JavaScript frontend that handles real-time display updates, heartbeat mechanisms, and client-side redirections

## Session Management
Uses UUID-based session identification stored in Streamlit's session state. Active users are tracked with timestamp-based heartbeat signals, and inactive sessions are automatically cleaned up using configurable timeout periods.

## Thread Safety
Implements thread-safe operations using Python's threading.Lock for concurrent user tracking, ensuring data consistency in multi-user environments.

## Configuration System
Supports both Python 3.11+ native tomllib and backward-compatible toml library for configuration parsing. Configuration files are cached and automatically reloaded when modified.

## Frontend Integration
JavaScript-based frontend component that communicates bidirectionally with the Python backend, handling real-time status updates, heartbeat signals, and automatic redirections when capacity limits are exceeded.

# External Dependencies

## Core Dependencies
- **Streamlit** (>=1.0.0): Primary framework for the web application component
- **streamlit-component-lib**: JavaScript library for Streamlit component communication (loaded via CDN)

## Configuration Dependencies
- **toml** (>=0.10.2): TOML configuration file parsing for Python versions < 3.11
- **tomllib**: Native Python 3.11+ TOML parsing library

## Development Dependencies
- **setuptools**: Package building and distribution
- **uuid**: Session ID generation (built-in Python module)
- **threading**: Concurrent user tracking (built-in Python module)
- **json**: Data serialization between frontend and backend (built-in Python module)

## Runtime Requirements
- Python 3.7+ compatibility
- No external database requirements (uses in-memory tracking)
- No external API dependencies
- Configuration via local TOML files