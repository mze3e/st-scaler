import streamlit as st
import streamlit.components.v1 as components
from typing import Optional, Dict, Any
import json
import threading
import time
import uuid
from .user_tracker import UserTracker
from .config_loader import ConfigLoader
from .health_checker import HealthChecker

# Global instances
_user_tracker = None
_config_loader = None
_health_checker = None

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

def _get_health_checker():
    """Get or create the global health checker instance"""
    global _health_checker
    if _health_checker is None:
        _health_checker = HealthChecker(check_interval=30, timeout=3)
    return _health_checker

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
    
    # Get tracker, config, and health checker instances
    user_tracker = _get_user_tracker()
    config_loader = _get_config_loader()
    health_checker = _get_health_checker()
    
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
    if 'max_users' in current_server and current_count >= current_server['max_users']:
        # Start background health checks if not already running
        health_checker.start_background_checks(config.get('servers', {}))
        
        # Find available healthy server with capacity
        healthy_servers = health_checker.get_healthy_servers(config.get('servers', {}))
        current_server_name = config.get('current_server_name')
        
        for server_name, server_config in healthy_servers.items():
            if server_name != current_server_name:
                # Found a healthy alternative server
                redirect_url = server_config['url']
                print(f"Redirecting to healthy server: {server_name} ({redirect_url})")
                break
        
        # If no healthy servers found, log the issue
        if not redirect_url:
            available_servers = list(config.get('servers', {}).keys())
            healthy_count = len(healthy_servers)
            print(f"No healthy servers available for redirect. Healthy: {healthy_count}/{len(available_servers)}")
            print(f"Health status: {health_checker.get_health_stats()['healthy_servers']}")
    
    # Display load balancer status
    max_users = current_server.get('max_users', 100)
    utilization_percent = int((current_count / max_users) * 100) if max_users > 0 else 0
    
    # Status styling based on utilization
    if utilization_percent >= 90:
        status_color = "#ff4b4b"  # Critical - red
        status_class = "critical"
    elif utilization_percent >= 70:
        status_color = "#ff8c00"  # Warning - orange
        status_class = "warning"
    else:
        status_color = "#00cc88"  # Active - green
        status_class = "active"
    
    # Create status display
    status_html = f"""
    <div style="
        background: #f0f2f6;
        border: 1px solid #e0e5eb;
        border-left: 4px solid {status_color};
        border-radius: 4px;
        padding: 12px;
        margin: 10px 0;
        font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'Roboto', sans-serif;
        font-size: 14px;
    ">
        <div style="font-weight: 600; color: #262730; margin-bottom: 4px;">
            Active Users: {current_count} / {max_users} ({utilization_percent}%)
        </div>
        <div style="font-size: 12px; color: #666;">
            User ID: {st.session_state.user_id}
        </div>
    </div>
    """
    
    # Display the status
    st.markdown(status_html, unsafe_allow_html=True)
    
    # Handle redirection if needed
    if redirect_url:
        # Show redirect notice
        redirect_notice = f"""
        <div style="
            background: #fff3cd;
            border: 1px solid #ffeaa7;
            border-radius: 4px;
            padding: 12px;
            margin: 10px 0;
            color: #856404;
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'Roboto', sans-serif;
        ">
            <strong>Demo Mode:</strong> Server capacity reached! Health check passed - users would be redirected to: <code>{redirect_url}</code>
            <br><small>This demo simulates the redirect behavior with health checks without actually redirecting to avoid test environment issues.</small>
        </div>
        """
        
        st.markdown(redirect_notice, unsafe_allow_html=True)
        
        # Add a button to simulate the redirect for testing
        if st.button("🔄 Simulate Redirect (Reset User Count)", key="simulate_redirect"):
            # Clear the current user to simulate them being redirected
            user_tracker.remove_user(st.session_state.user_id)
            st.session_state.load_balancer_active = False
            st.rerun()
        
        # Return redirect info
        component_value = {
            'type': 'redirect',
            'user_id': st.session_state.user_id,
            'redirect_url': redirect_url,
            'timestamp': time.time()
        }
    else:
        # Simulate heartbeat by updating user tracker
        user_tracker.update_heartbeat(st.session_state.user_id)
        
        # Return heartbeat info
        component_value = {
            'type': 'heartbeat',
            'user_id': st.session_state.user_id,
            'current_users': current_count,
            'timestamp': time.time()
        }
    
    # Start cleanup thread if not already running
    if not user_tracker._cleanup_thread_started:
        cleanup_thread = threading.Thread(
            target=user_tracker.cleanup_inactive_users,
            args=(session_timeout,),
            daemon=True
        )
        cleanup_thread.start()
        user_tracker._cleanup_thread_started = True
    
    # Use Streamlit's rerun instead of JavaScript reload to maintain session state
    if not redirect_url:
        # Schedule automatic rerun to maintain heartbeat
        import asyncio
        try:
            # Use rerun with delay to maintain user session
            if 'last_heartbeat' not in st.session_state:
                st.session_state.last_heartbeat = time.time()
            elif time.time() - st.session_state.last_heartbeat >= heartbeat_interval:
                st.session_state.last_heartbeat = time.time()
                st.rerun()
        except:
            # Fallback to simple JavaScript refresh but preserve session
            refresh_script = """
            <script>
                // Only refresh if we haven't refreshed recently
                var lastRefresh = sessionStorage.getItem('last_refresh');
                var now = Date.now();
                if (!lastRefresh || (now - lastRefresh) > """ + str(heartbeat_interval * 1000) + """) {
                    sessionStorage.setItem('last_refresh', now);
                    setTimeout(function() {
                        window.location.reload();
                    }, """ + str(heartbeat_interval * 1000) + """);
                }
            </script>
            """
            st.markdown(refresh_script, unsafe_allow_html=True)
    
    return component_value
