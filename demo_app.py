"""
Demo application showcasing the Streamlit Load Balancer Component
"""

import streamlit as st
import time
import random
from streamlit_load_balancer import load_balancer_component, HealthChecker, render_monitoring_dashboard

# Configure page
st.set_page_config(
    page_title="Load Balancer Demo",
    page_icon="⚖️",
    layout="wide"
)

def main():
    """Main demo application"""
    
    st.title("⚖️ Streamlit Load Balancer Demo")
    st.markdown("---")
    
    # Create tabs for different views
    tab1, tab2 = st.tabs(["🔄 Load Balancer", "📊 Monitoring Dashboard"])
    
    with tab1:
        render_main_demo()
    
    with tab2:
        render_monitoring_tab()


def render_main_demo():
    """Render the main load balancer demo"""
    
    # Add the load balancer component
    st.subheader("🔄 Load Balancer Status")
    st.markdown(
        "This component automatically tracks active users and redirects traffic "
        "when server capacity is reached. The configuration is loaded from `load_balancer_config.toml`."
    )
    
    # Show load balancing strategy information
    try:
        from streamlit_load_balancer.config_loader import ConfigLoader
        
        config_loader = ConfigLoader()
        config = config_loader.load_config("load_balancer_config.toml")
        
        if config:
            lb_strategy = config.get('load_balancing', {}).get('strategy', 'round_robin')
            
            # Create info box about load balancing
            strategy_info = f"""
            <div style="
                background-color: #e3f2fd;
                padding: 12px;
                border-radius: 5px;
                border-left: 4px solid #2196f3;
                margin: 10px 0;
                font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'Roboto', sans-serif;
            ">
                <strong>🎯 Load Balancing Strategy:</strong> <code>{lb_strategy}</code>
                <br><small>Algorithm used for intelligent server selection and traffic distribution</small>
            </div>
            """
            st.markdown(strategy_info, unsafe_allow_html=True)
    except Exception:
        pass  # Fallback silently
    
    # Load balancer component
    component_result = load_balancer_component(
        config_file="load_balancer_config.toml",
        key="main_load_balancer",
        heartbeat_interval=10,  # More frequent for demo
        session_timeout=60      # Shorter timeout for demo - cleanup faster
    )
    
    # Display component result if available
    if component_result:
        st.subheader("📊 Component Response")
        st.json(component_result)
    
    # Demo content
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("🎯 Demo Controls")
        
        # Simulate user activity
        if st.button("🔄 Refresh Page", help="Simulates user activity"):
            st.rerun()
        
        # Display session info
        if hasattr(st.session_state, 'user_id'):
            st.info(f"**Session ID:** {st.session_state.user_id}")
        
        # Simulate load
        if st.button("⚡ Simulate High Load"):
            with st.spinner("Simulating multiple user sessions..."):
                time.sleep(2)
            st.success("Load simulation complete!")
        
        # Configuration viewer
        st.subheader("⚙️ Current Configuration")
        try:
            with open("load_balancer_config.toml", "r") as f:
                config_content = f.read()
            st.code(config_content, language="toml")
        except FileNotFoundError:
            st.error("Configuration file not found!")
    
    with col2:
        st.subheader("📈 Server Metrics & Health")
        
        # Server health status (if available)
        try:
            health_checker = HealthChecker()
            # Try to load config to show server health
            try:
                from streamlit_load_balancer.config_loader import ConfigLoader
                config_loader = ConfigLoader()
                config = config_loader.load_config("load_balancer_config.toml")
                
                if config:
                    servers = config.get('servers', {})
                    healthy_servers = health_checker.get_healthy_servers(servers)
                    
                    # Server status indicators with health checks
                    server_cols = st.columns(3)
                    server_names = ['primary', 'secondary', 'tertiary']
                    
                    for i, server_name in enumerate(server_names):
                        with server_cols[i]:
                            if server_name in servers:
                                is_healthy = server_name in healthy_servers
                                status = "🟢 Healthy" if is_healthy else "🔴 Unhealthy"
                                current_server = config.get('current_server', {}).get('name', '') == server_name
                                
                                st.metric(
                                    label=f"{server_name.title()} Server", 
                                    value=status,
                                    delta="Active" if current_server else "Standby"
                                )
            except Exception:
                # Fallback to simulated metrics
                col_a, col_b, col_c = st.columns(3)
                
                with col_a:
                    st.metric(
                        label="Primary Server", 
                        value="🟢 Online", 
                        delta="Active"
                    )
                
                with col_b:
                    st.metric(
                        label="Secondary Server", 
                        value="🟢 Healthy", 
                        delta="Standby"
                    )
                
                with col_c:
                    st.metric(
                        label="Tertiary Server", 
                        value="🟢 Healthy", 
                        delta="Standby"
                    )
        except Exception:
            # Default metrics if health checker fails
            st.info("Health check system initializing...")
        
        # Usage chart placeholder
        st.subheader("📊 Usage Over Time")
        import pandas as pd
        chart_data = pd.DataFrame({
            'Time': [f"{i:02d}:00" for i in range(24)],
            'Users': [random.randint(1, 10) for _ in range(24)]  # Avoid 0 to fix Infinite extent error
        })
        st.line_chart(chart_data.set_index('Time'))
    
    # Information sections
    st.markdown("---")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("🔧 How It Works")
        st.markdown("""
        1. **User Tracking**: The component tracks active users using unique session IDs
        2. **Heartbeat Monitoring**: JavaScript sends periodic heartbeat signals
        3. **Threshold Checking**: When user count exceeds configured limits, redirection is triggered
        4. **Automatic Redirect**: Users are automatically redirected to available servers
        5. **Configuration**: All settings are managed via the TOML configuration file
        """)
    
    with col2:
        st.subheader("⚡ Features")
        st.markdown("""
        - ✅ Real-time user tracking
        - ✅ Configurable server endpoints
        - ✅ JavaScript-based redirection
        - ✅ Session-based monitoring
        - ✅ Heartbeat mechanism
        - ✅ TOML configuration support
        - ✅ Pip-installable package
        - ✅ Thread-safe operations
        """)
    
    # Footer
    st.markdown("---")
    st.markdown(
        "<div style='text-align: center; color: #666;'>"
        "💡 <strong>Tip:</strong> Open multiple browser tabs to test the load balancing functionality!"
        "</div>", 
        unsafe_allow_html=True
    )

def render_monitoring_tab():
    """Render the monitoring dashboard tab"""
    try:
        # Get the required instances from the load balancer component
        from streamlit_load_balancer.component import _get_user_tracker, _get_health_checker, _get_load_balancer, _get_config_loader
        
        user_tracker = _get_user_tracker()
        health_checker = _get_health_checker()
        config_loader = _get_config_loader()
        
        # Load config to get strategy for load balancer
        config = config_loader.load_config("load_balancer_config.toml")
        lb_strategy = config.get('load_balancing', {}).get('strategy', 'round_robin') if config else 'round_robin'
        load_balancer = _get_load_balancer(strategy=lb_strategy)
        
        # Render the monitoring dashboard
        render_monitoring_dashboard(
            user_tracker=user_tracker,
            health_checker=health_checker, 
            load_balancer=load_balancer,
            config_loader=config_loader,
            config_file="load_balancer_config.toml"
        )
    except Exception as e:
        st.error(f"Unable to load monitoring dashboard: {e}")
        st.info("The monitoring dashboard requires the load balancer component to be initialized first. Please visit the Load Balancer tab first.")


if __name__ == "__main__":
    main()
