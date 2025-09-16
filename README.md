# Streamlit Load Balancer Component

A custom Streamlit component that provides automatic user load balancing with configurable server endpoints and traffic redirection. This component tracks concurrent active users in real-time and automatically redirects users to available servers when capacity limits are exceeded.

## Features

- 🔄 **Real-time User Tracking**: Monitors active users with session-based tracking
- ⚙️ **TOML Configuration**: Easy configuration management via TOML files
- 🚀 **Automatic Redirection**: JavaScript-based redirection when limits are exceeded
- 💓 **Heartbeat Mechanism**: Detects active/inactive users automatically
- 🎯 **Configurable Thresholds**: Set custom user limits per server endpoint
- 📦 **Pip Installable**: Easy installation and integration
- 🛡️ **Thread-Safe**: Concurrent user tracking with proper synchronization

## Installation

```bash
pip install streamlit-load-balancer
