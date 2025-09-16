import threading
import time
from typing import Dict, List, Optional, Any, Set
from urllib.parse import urlparse
import logging

class HealthChecker:
    """Async health checker for load balancer server endpoints"""
    
    def __init__(self, check_interval: int = 30, timeout: int = 5):
        self.check_interval = check_interval
        self.timeout = timeout
        self._healthy_servers: Dict[str, bool] = {}
        self._last_check: Dict[str, float] = {}
        self._check_lock = threading.Lock()
        self._checker_thread = None
        self._running = False
        
    def is_server_healthy(self, server_name: str, server_url: str) -> bool:
        """
        Check if a server is healthy (with caching)
        
        Args:
            server_name: Name of the server
            server_url: URL of the server to check
            
        Returns:
            True if server is healthy, False otherwise
        """
        with self._check_lock:
            # For demo/relative URLs, assume they're healthy
            if server_url.startswith(('/', '?')):
                return True
            
            # Check cache first
            if server_name in self._healthy_servers:
                last_check = self._last_check.get(server_name, 0)
                if time.time() - last_check < self.check_interval:
                    return self._healthy_servers[server_name]
            
            # Perform synchronous health check
            return self._sync_health_check(server_name, server_url)
    
    def _sync_health_check(self, server_name: str, server_url: str) -> bool:
        """
        Synchronous health check for a single server
        
        Args:
            server_name: Name of the server
            server_url: URL of the server
            
        Returns:
            True if healthy, False otherwise
        """
        try:
            import requests
            response = requests.get(server_url, timeout=self.timeout)
            is_healthy = response.status_code < 500
            
            # Update cache
            self._healthy_servers[server_name] = is_healthy
            self._last_check[server_name] = time.time()
            
            return is_healthy
            
        except ImportError:
            # Fallback without requests library
            try:
                import urllib.request
                import urllib.error
                
                req = urllib.request.Request(server_url)
                urllib.request.urlopen(req, timeout=self.timeout)
                
                self._healthy_servers[server_name] = True
                self._last_check[server_name] = time.time()
                return True
                
            except Exception:
                self._healthy_servers[server_name] = False
                self._last_check[server_name] = time.time()
                return False
                
        except Exception:
            # Mark as unhealthy on any error
            self._healthy_servers[server_name] = False
            self._last_check[server_name] = time.time()
            return False
    
    def get_healthy_servers(self, servers: Dict[str, Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
        """
        Get list of healthy servers from the provided server configuration
        
        Args:
            servers: Dictionary of server configurations
            
        Returns:
            Dictionary of healthy servers only
        """
        healthy_servers = {}
        
        for server_name, server_config in servers.items():
            server_url = server_config.get('url', '')
            if self.is_server_healthy(server_name, server_url):
                healthy_servers[server_name] = server_config
        
        return healthy_servers
    
    def start_background_checks(self, servers: Dict[str, Dict[str, Any]]) -> None:
        """
        Start background health checks for all servers
        
        Args:
            servers: Dictionary of server configurations
        """
        if self._running:
            return
            
        self._running = True
        self._checker_thread = threading.Thread(
            target=self._background_check_loop,
            args=(servers,),
            daemon=True
        )
        self._checker_thread.start()
    
    def _background_check_loop(self, servers: Dict[str, Dict[str, Any]]) -> None:
        """Background loop for periodic health checks"""
        while self._running:
            try:
                for server_name, server_config in servers.items():
                    server_url = server_config.get('url', '')
                    if server_url and not server_url.startswith(('/', '?')):
                        self._sync_health_check(server_name, server_url)
                
                time.sleep(self.check_interval)
                
            except Exception as e:
                logging.error(f"Error in health check loop: {e}")
                time.sleep(5)  # Short sleep before retrying
    
    def stop_background_checks(self) -> None:
        """Stop background health checks"""
        self._running = False
        if self._checker_thread:
            self._checker_thread.join(timeout=2)
    
    def get_health_stats(self) -> Dict[str, Any]:
        """
        Get current health statistics
        
        Returns:
            Dictionary containing health stats
        """
        with self._check_lock:
            return {
                'healthy_servers': dict(self._healthy_servers),
                'last_checks': dict(self._last_check),
                'check_interval': self.check_interval,
                'timeout': self.timeout
            }