"""
Monitoring dashboard for load balancer metrics and analytics
"""

import streamlit as st
import pandas as pd
import time
from typing import Dict, List, Any, Optional
from .user_tracker import UserTracker
from .health_checker import HealthChecker
from .load_balancer import LoadBalancer
from .config_loader import ConfigLoader
import json


class MonitoringDashboard:
    """Real-time monitoring dashboard for load balancer system"""
    
    def __init__(self, user_tracker: UserTracker, health_checker: HealthChecker, 
                 load_balancer: LoadBalancer, config_loader: ConfigLoader):
        self.user_tracker = user_tracker
        self.health_checker = health_checker
        self.load_balancer = load_balancer
        self.config_loader = config_loader
        self.refresh_interval = 5  # seconds
    
    def render_dashboard(self, config_file: str = "load_balancer_config.toml") -> None:
        """
        Render the complete monitoring dashboard
        
        Args:
            config_file: Path to configuration file
        """
        config = self.config_loader.load_config(config_file)
        if not config:
            st.error("Unable to load configuration for monitoring dashboard")
            return
        
        st.header("📊 Load Balancer Monitoring Dashboard")
        st.markdown("Real-time monitoring of server performance, user distribution, and system health")
        
        # Auto-refresh functionality
        auto_refresh = st.checkbox("🔄 Auto-refresh (5 seconds)", value=False)
        if auto_refresh:
            # Initialize refresh timestamp in session state if not exists
            if 'last_refresh_time' not in st.session_state:
                st.session_state.last_refresh_time = time.time()
            
            # Check if enough time has passed for refresh
            current_time = time.time()
            if current_time - st.session_state.last_refresh_time >= self.refresh_interval:
                st.session_state.last_refresh_time = current_time
                st.rerun()
        
        # Main metrics row
        self._render_overview_metrics(config)
        
        st.markdown("---")
        
        # Two-column layout for detailed monitoring
        col1, col2 = st.columns(2)
        
        with col1:
            self._render_server_distribution(config)
            st.markdown("---")
            self._render_load_balancing_activity(config)
        
        with col2:
            self._render_health_status(config)
            st.markdown("---")
            self._render_performance_metrics(config)
    
    def _render_overview_metrics(self, config: Dict[str, Any]) -> None:
        """Render high-level overview metrics"""
        
        # Get server and user data
        servers = config.get('servers', {})
        total_users = self.user_tracker.get_active_user_count()
        server_counts = self.user_tracker.get_all_server_counts()
        health_stats = self.health_checker.get_health_stats()
        
        # Calculate aggregate stats
        healthy_servers = sum(1 for server in servers if health_stats['healthy_servers'].get(server, True))
        total_capacity = sum(server_config.get('max_users', 100) for server_config in servers.values())
        utilization = (total_users / total_capacity * 100) if total_capacity > 0 else 0
        
        # Display metrics in columns
        metric_cols = st.columns(4)
        
        with metric_cols[0]:
            st.metric(
                label="🧑‍💻 Total Active Users",
                value=total_users,
                delta=f"{len(servers)} servers"
            )
        
        with metric_cols[1]:
            st.metric(
                label="🟢 Healthy Servers",
                value=f"{healthy_servers}/{len(servers)}",
                delta="All systems" if healthy_servers == len(servers) else "Issues detected",
                delta_color="normal" if healthy_servers == len(servers) else "inverse"
            )
        
        with metric_cols[2]:
            st.metric(
                label="📈 System Utilization",
                value=f"{utilization:.1f}%",
                delta=f"{total_capacity} total capacity"
            )
        
        with metric_cols[3]:
            current_strategy = self.load_balancer.strategy_name
            st.metric(
                label="⚖️ Load Balancing",
                value=current_strategy.replace('_', ' ').title(),
                delta="Active algorithm"
            )
    
    def _render_server_distribution(self, config: Dict[str, Any]) -> None:
        """Render user distribution across servers"""
        st.subheader("🏢 Server User Distribution")
        
        servers = config.get('servers', {})
        server_counts = self.user_tracker.get_all_server_counts()
        current_server_name = config.get('current_server', {}).get('name', 'primary')
        
        # Create distribution data
        distribution_data = []
        for server_name, server_config in servers.items():
            user_count = server_counts.get(server_name, 0)
            max_users = server_config.get('max_users', 100)
            utilization = (user_count / max_users * 100) if max_users > 0 else 0
            weight = server_config.get('weight', 1)
            is_current = server_name == current_server_name
            
            distribution_data.append({
                'Server': server_name.title(),
                'Users': user_count,
                'Capacity': max_users,
                'Utilization (%)': f"{utilization:.1f}%",
                'Weight': weight,
                'Status': '🔵 Current' if is_current else '⚪ Standby'
            })
        
        if distribution_data:
            df = pd.DataFrame(distribution_data)
            st.dataframe(df, use_container_width=True, hide_index=True)
            
            # Visual utilization bars
            st.markdown("**Server Capacity Utilization:**")
            for server_data in distribution_data:
                server_name = server_data['Server']
                users = server_data['Users']
                capacity = server_data['Capacity']
                utilization = users / capacity if capacity > 0 else 0
                
                # Color coding based on utilization
                if utilization >= 0.9:
                    color = "red"
                elif utilization >= 0.7:
                    color = "orange"  
                elif utilization >= 0.5:
                    color = "yellow"
                else:
                    color = "green"
                
                st.progress(int(utilization * 100), text=f"{server_name}: {users}/{capacity} users ({utilization*100:.1f}%)")
        else:
            st.info("No server data available")
    
    def _render_health_status(self, config: Dict[str, Any]) -> None:
        """Render server health status"""
        st.subheader("❤️ Server Health Status")
        
        servers = config.get('servers', {})
        health_stats = self.health_checker.get_health_stats()
        response_times = self.health_checker.get_all_response_times()
        
        # Health status table
        health_data = []
        for server_name, server_config in servers.items():
            is_healthy = health_stats['healthy_servers'].get(server_name, True)
            last_check = health_stats['last_checks'].get(server_name)
            avg_response_time = None
            
            # Calculate average response time
            server_response_times = response_times.get(server_name, [])
            if server_response_times and isinstance(server_response_times, list):
                avg_response_time = sum(server_response_times) / len(server_response_times)
            
            health_data.append({
                'Server': server_name.title(),
                'Status': '🟢 Healthy' if is_healthy else '🔴 Unhealthy',
                'Response Time': f"{avg_response_time:.2f}ms" if avg_response_time else "N/A",
                'URL': server_config.get('url', 'N/A'),
                'Last Check': time.strftime('%H:%M:%S', time.localtime(last_check)) if last_check else "Never"
            })
        
        if health_data:
            df = pd.DataFrame(health_data)
            st.dataframe(df, use_container_width=True, hide_index=True)
        else:
            st.info("No health data available")
    
    def _render_load_balancing_activity(self, config: Dict[str, Any]) -> None:
        """Render load balancing activity and decisions"""
        st.subheader("⚖️ Load Balancing Activity")
        
        # Strategy information
        strategy_info = self.load_balancer.get_strategy_info()
        
        st.write(f"**Current Strategy:** {strategy_info['strategy_name'].replace('_', ' ').title()}")
        st.write(f"**Algorithm Class:** {strategy_info['strategy_class']}")
        
        # Available strategies
        available_strategies = strategy_info['available_strategies']
        st.write("**Available Strategies:**")
        for i, strategy in enumerate(available_strategies, 1):
            icon = "🔵" if strategy == strategy_info['strategy_name'] else "⚪"
            st.write(f"{icon} {strategy.replace('_', ' ').title()}")
        
        # Recent activity simulation (in a real system, this would track actual decisions)
        st.subheader("📋 Recent Activity Log")
        
        # Create sample activity data based on current state
        current_server = config.get('current_server', {}).get('name', 'primary')
        server_counts = self.user_tracker.get_all_server_counts()
        current_count = server_counts.get(current_server, 0)
        max_users = config.get('current_server', {}).get('max_users', 5)
        
        activity_data = []
        timestamp = time.strftime('%H:%M:%S')
        
        if current_count >= max_users:
            activity_data.append({
                'Time': timestamp,
                'Event': 'Capacity Check',
                'Details': f'Server {current_server} at capacity ({current_count}/{max_users})',
                'Action': 'Evaluating redirection'
            })
        else:
            activity_data.append({
                'Time': timestamp,
                'Event': 'Normal Operation',
                'Details': f'Server {current_server} has capacity ({current_count}/{max_users})',
                'Action': 'No action needed'
            })
        
        # Add health check activity
        health_stats = self.health_checker.get_health_stats()
        for server_name, is_healthy in health_stats['healthy_servers'].items():
            status = "Passed" if is_healthy else "Failed"
            activity_data.append({
                'Time': timestamp,
                'Event': 'Health Check',
                'Details': f'Server {server_name} health check',
                'Action': f'Status: {status}'
            })
        
        if activity_data:
            df = pd.DataFrame(activity_data)
            st.dataframe(df, use_container_width=True, hide_index=True)
        else:
            st.info("No recent activity to display")
    
    def _render_performance_metrics(self, config: Dict[str, Any]) -> None:
        """Render performance metrics and analytics"""
        st.subheader("📊 Performance Analytics")
        
        # System performance indicators
        servers = config.get('servers', {})
        response_times = self.health_checker.get_all_response_times()
        server_counts = self.user_tracker.get_all_server_counts()
        
        # Performance summary
        total_servers = len(servers)
        responding_servers = sum(1 for rt in response_times.values() if rt)
        avg_response_time = 0
        
        if responding_servers > 0:
            all_times = []
            for times in response_times.values():
                if times and isinstance(times, list):
                    all_times.extend(times)
            if all_times:
                avg_response_time = sum(all_times) / len(all_times)
        
        perf_cols = st.columns(2)
        
        with perf_cols[0]:
            st.metric(
                label="📡 Avg Response Time",
                value=f"{avg_response_time:.2f}ms" if avg_response_time > 0 else "N/A",
                delta=f"{responding_servers}/{total_servers} responding"
            )
        
        with perf_cols[1]:
            load_variance = 0
            if server_counts:
                counts = list(server_counts.values())
                if len(counts) > 1:
                    mean_count = sum(counts) / len(counts)
                    load_variance = sum((c - mean_count) ** 2 for c in counts) / len(counts)
            
            st.metric(
                label="⚖️ Load Balance Score",
                value=f"{100 - min(100, load_variance * 10):.1f}/100",
                delta="Lower variance = better balance"
            )
        
        # Configuration summary
        st.subheader("⚙️ System Configuration")
        
        config_summary = {
            'Load Balancing Strategy': config.get('load_balancing', {}).get('strategy', 'round_robin'),
            'Heartbeat Interval': f"{config.get('load_balancing', {}).get('heartbeat_interval', 30)}s",
            'Session Timeout': f"{config.get('load_balancing', {}).get('session_timeout', 300)}s",
            'Total Servers': len(servers),
            'Monitoring Enabled': config.get('monitoring', {}).get('enable_logging', True)
        }
        
        for key, value in config_summary.items():
            st.write(f"**{key}:** {value}")


def render_monitoring_dashboard(user_tracker: UserTracker, health_checker: HealthChecker, 
                               load_balancer: LoadBalancer, config_loader: ConfigLoader,
                               config_file: str = "load_balancer_config.toml") -> None:
    """
    Convenience function to render monitoring dashboard
    
    Args:
        user_tracker: UserTracker instance
        health_checker: HealthChecker instance
        load_balancer: LoadBalancer instance
        config_loader: ConfigLoader instance
        config_file: Configuration file path
    """
    dashboard = MonitoringDashboard(user_tracker, health_checker, load_balancer, config_loader)
    dashboard.render_dashboard(config_file)