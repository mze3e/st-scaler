"""
Streamlit Load Balancer Component

A custom Streamlit component that provides automatic user load balancing
with configurable server endpoints and traffic redirection.
"""

from .component import load_balancer_component

__version__ = "1.0.0"
__all__ = ["load_balancer_component"]
