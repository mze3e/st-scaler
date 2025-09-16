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
from .load_balancer import LoadBalancer
from .graceful_degradation import GracefulDegradationManager, render_degradation_status
from .javascript_callbacks import JavaScriptCallbackManager, render_custom_callbacks

# Global instances
_user_tracker = None
_config_loader = None
_health_checker = None
_load_balancer = None
_degradation_manager = None
_callback_manager = None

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

def _get_load_balancer(strategy: str = 'round_robin'):
    """Get or create the global load balancer instance"""
    global _load_balancer
    if _load_balancer is None or _load_balancer.strategy_name != strategy:
        _load_balancer = LoadBalancer(strategy=strategy)
    return _load_balancer

def _get_degradation_manager():
    """Get or create the global degradation manager instance"""
    global _degradation_manager
    if _degradation_manager is None:
        _degradation_manager = GracefulDegradationManager(
            max_queue_size=100,
            queue_timeout=300,
            degradation_threshold=0.8
        )
        _degradation_manager.start_background_cleanup()
    return _degradation_manager

def _get_callback_manager():
    """Get or create the global JavaScript callback manager instance"""
    global _callback_manager
    if _callback_manager is None:
        _callback_manager = JavaScriptCallbackManager()
    return _callback_manager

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
    
    # Initialize JavaScript API early so users can register callbacks
    callback_manager = _get_callback_manager()
    from .javascript_callbacks import create_callback_interface
    api_script = create_callback_interface(callback_manager)
    components.html(api_script, height=0)
    
    # Initialize session state
    if 'user_id' not in st.session_state:
        st.session_state.user_id = str(uuid.uuid4())
    
    if 'load_balancer_active' not in st.session_state:
        st.session_state.load_balancer_active = True
    
    # Get all system instances
    user_tracker = _get_user_tracker()
    config_loader = _get_config_loader()
    health_checker = _get_health_checker()
    degradation_manager = _get_degradation_manager()
    callback_manager = _get_callback_manager()
    
    # Get load balancing strategy from config
    config = config_loader.load_config(config_file)
    lb_strategy = config.get('load_balancing', {}).get('strategy', 'round_robin')
    load_balancer = _get_load_balancer(strategy=lb_strategy)
    
    # Configuration already loaded above for strategy detection
    
    if not config:
        st.error(f"Failed to load configuration from {config_file}")
        return None
    
    # Register current user with the current server name
    current_server_name = config.get('current_server', {}).get('name', 'primary')
    user_tracker.register_user(st.session_state.user_id, current_server_name)
    
    # Get current user count for the current server and determine redirect
    redirect_url = None
    current_server = config.get('current_server', {})
    
    # Use per-server count instead of total active users
    current_server_user_count = user_tracker.get_server_user_count(current_server_name)
    
    
    # Check if current server has exceeded threshold using per-server count
    if 'max_users' in current_server and current_server_user_count >= current_server['max_users']:
        # Start background health checks if not already running
        health_checker.start_background_checks(config.get('servers', {}))
        
        # Find available healthy server with capacity using load balancing
        healthy_servers = health_checker.get_healthy_servers(config.get('servers', {}))
        
        # Filter healthy servers by capacity using actual per-server counts
        available_servers = {}
        for server_name, server_config in healthy_servers.items():
            max_capacity = server_config.get('max_users', 100)
            # Use actual per-server user count
            server_user_count = user_tracker.get_server_user_count(server_name)
            if server_user_count < max_capacity:
                available_servers[server_name] = server_config
        
        # Use filtered available servers for load balancing
        healthy_servers = available_servers
        
        # Update load balancer with current server stats
        for server_name in healthy_servers:
            # Use actual per-server user count
            server_user_count = user_tracker.get_server_user_count(server_name)
            
            # Get response time if available from health checker
            response_time = None
            if hasattr(health_checker, 'get_server_response_time'):
                response_time = health_checker.get_server_response_time(server_name)
            
            load_balancer.update_server_stats(server_name, server_user_count, response_time)
        
        # Use load balancer to select best server
        selected_server = load_balancer.select_server(healthy_servers, current_server_name)
        
        if selected_server:
            server_name, server_config = selected_server
            redirect_url = server_config['url']
            print(f"Load balancer ({lb_strategy}) selected server: {server_name} ({redirect_url})")
            
            # Assign user to the selected server
            user_tracker.assign_user_to_server(st.session_state.user_id, server_name)
        else:
            # No servers with available capacity - use graceful degradation
            all_servers = config.get('servers', {})
            all_healthy_servers = health_checker.get_healthy_servers(all_servers)
            server_user_counts = user_tracker.get_all_server_counts()
            
            print(f"No servers with available capacity - activating graceful degradation")
            
            admitted, message, alternative_action = degradation_manager.handle_capacity_exceeded(
                st.session_state.user_id, all_servers, server_user_counts, all_healthy_servers
            )
            
            if admitted and alternative_action and alternative_action in all_servers:
                # User was admitted to an over-capacity server
                redirect_url = all_servers[alternative_action]['url']
                user_tracker.assign_user_to_server(st.session_state.user_id, alternative_action)
                print(f"Graceful degradation admitted user to {alternative_action}")
                
                # Show special degradation notice for over-capacity admission
                degradation_notice = f"""
                <div style="
                    background: #ffe4b5;
                    border: 1px solid #ff8c00;
                    border-radius: 4px;
                    padding: 12px;
                    margin: 10px 0;
                    color: #cc5500;
                    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'Roboto', sans-serif;
                ">
                    <strong>⚠️ Graceful Degradation:</strong> {message}
                    <br><small>You've been admitted despite high system load. Performance may be impacted.</small>
                </div>
                """
                st.markdown(degradation_notice, unsafe_allow_html=True)
            else:
                # User was queued or rejected - show degradation status
                print(f"Graceful degradation: {alternative_action} - {message}")
                
                # Display degradation status to user
                render_degradation_status(degradation_manager)
                
                # Show the degradation message to user
                if alternative_action == "queue":
                    st.info(message)
                    
                    # Add queue JavaScript callbacks
                    queue_status = degradation_manager.get_queue_status()
                    queue_size = queue_status.get('queue_size', 0)
                    # Calculate queue position (user is at the end of queue)
                    queue_position = queue_size  # User's position is the current queue size + 1 but display current size
                    queue_data = {
                        'position': queue_position,
                        'estimated_wait': queue_position * 30,  # 30 seconds per position
                        'size': degradation_manager.max_queue_size,
                        'timestamp': time.time()
                    }
                    render_custom_callbacks(callback_manager, 'queue', queue_data)
                    
                elif alternative_action == "retry_later":
                    st.error(message)
                    
                    # Add error JavaScript callbacks
                    error_data = {
                        'error_type': 'server_unavailable',
                        'user_id': st.session_state.user_id,
                        'timestamp': time.time(),
                        'message': message
                    }
                    render_custom_callbacks(callback_manager, 'error', error_data)
                    
                else:
                    st.warning(message)
                
                # Clear redirect_url since user is not being redirected
                redirect_url = None
    
    # Display load balancer status using per-server count
    max_users = current_server.get('max_users', 100)
    utilization_percent = int((current_server_user_count / max_users) * 100) if max_users > 0 else 0
    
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
            Active Users on {current_server_name}: {current_server_user_count} / {max_users} ({utilization_percent}%)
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
        
        # Add JavaScript callbacks for redirect handling
        redirect_data = {
            'redirect_url': redirect_url,
            'user_id': st.session_state.user_id,
            'server_name': server_name,  # Use actual server name from selected_server tuple
            'strategy': lb_strategy,
            'reason': 'capacity_exceeded',
            'timestamp': time.time(),
            'delay': 3000  # 3 second delay before redirect in demo mode
        }
        
        render_custom_callbacks(callback_manager, 'redirect', redirect_data)
        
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
            'server_name': redirect_data['server_name'],
            'timestamp': time.time()
        }
    else:
        # Simulate heartbeat by updating user tracker
        user_tracker.update_heartbeat(st.session_state.user_id)
        
        # Return heartbeat info
        component_value = {
            'type': 'heartbeat',
            'user_id': st.session_state.user_id,
            'current_users': current_server_user_count,
            'server_name': current_server_name,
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
