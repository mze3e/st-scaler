import os
import streamlit as st
import streamlit.components.v1 as components
from typing import Optional, Dict, Any
import json
import threading
import time
import uuid
from .user_tracker import UserTracker
from .config_loader import ConfigLoader

# Create a custom component
_component_func = components.declare_component(
    "load_balancer_component",
    path=os.path.join(os.path.dirname(__file__), "frontend"),
)

# Global user tracker instance
_user_tracker = None
_config_loader = None

def _get_user_tracker():
    """Get or create the global user tracker instance"""
    global _user_tracker
    if _user_tracker is None:
        _user_tracker = UserTracker()
    return _user_tracker

def _get_config_loader():
    """Get or create the global config loader instance"""
    global _config_loader
    if _config_loader is None:
        _config_loader = ConfigLoader()
    return _config_loader

def load_balancer_component(
    config_file: str = "load_balancer_config.toml",
    key: Optional[str] = None,
    heartbeat_interval: int = 30,
    session_timeout: int = 300
) -> Optional[Dict[str, Any]]:
    """
    Streamlit Load Balancer Component
    
    Args:
        config_file: Path to the TOML configuration file
        key: Unique key for the component instance
        heartbeat_interval: Interval in seconds for sending heartbeat signals
        session_timeout: Timeout in seconds for inactive sessions
    
    Returns:
        Dictionary containing component data or None
    """
    
    # Initialize session state
    if 'user_id' not in st.session_state:
        st.session_state.user_id = str(uuid.uuid4())
    
    if 'load_balancer_active' not in st.session_state:
        st.session_state.load_balancer_active = True
    
    # Get tracker and config instances
    user_tracker = _get_user_tracker()
    config_loader = _get_config_loader()
    
    # Load configuration
    config = config_loader.load_config(config_file)
    
    if not config:
        st.error(f"Failed to load configuration from {config_file}")
        return None
    
    # Register current user
    user_tracker.register_user(st.session_state.user_id)
    
    # Get current user count and determine redirect
    current_count = user_tracker.get_active_user_count()
    redirect_url = None
    current_server = config.get('current_server', {})
    
    # Check if current server has exceeded threshold
    if 'max_users' in current_server and current_count > current_server['max_users']:
        # Find available server with capacity
        for server_name, server_config in config.get('servers', {}).items():
            if server_name != config.get('current_server_name'):
                # For demo purposes, we'll assume other servers have capacity
                # In production, you'd check actual server loads
                redirect_url = server_config['url']
                break
    
    # Prepare data for frontend component
    component_data = {
        'user_id': st.session_state.user_id,
        'current_users': current_count,
        'max_users': current_server.get('max_users', 100),
        'redirect_url': redirect_url,
        'heartbeat_interval': heartbeat_interval * 1000,  # Convert to milliseconds
        'config': config
    }
    
    # Call the frontend component
    component_value = _component_func(
        data=json.dumps(component_data),
        key=key,
        default=None
    )
    
    # Handle component responses
    if component_value:
        if component_value.get('type') == 'heartbeat':
            user_tracker.update_heartbeat(st.session_state.user_id)
        elif component_value.get('type') == 'redirect':
            st.session_state.load_balancer_active = False
    
    # Start cleanup thread if not already running
    if not hasattr(user_tracker, '_cleanup_thread_started'):
        cleanup_thread = threading.Thread(
            target=user_tracker.cleanup_inactive_users,
            args=(session_timeout,),
            daemon=True
        )
        cleanup_thread.start()
        user_tracker._cleanup_thread_started = True
    
    return component_value
