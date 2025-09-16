"""
Streamlit Load Balancer Component

A custom Streamlit component that provides automatic user load balancing
with configurable server endpoints and traffic redirection.
"""

from .component import load_balancer_component
from .health_checker import HealthChecker
from .load_balancer import LoadBalancer
from .monitoring import render_monitoring_dashboard
from .graceful_degradation import GracefulDegradationManager, render_degradation_status
from .javascript_callbacks import JavaScriptCallbackManager, render_custom_callbacks

__version__ = "1.0.0"
__all__ = ["load_balancer_component", "HealthChecker", "LoadBalancer", "render_monitoring_dashboard", "GracefulDegradationManager", "render_degradation_status", "JavaScriptCallbackManager", "render_custom_callbacks"]
