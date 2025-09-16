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
        self._response_times: Dict[str, List[float]] = {}  # server_name -> list of recent response times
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
        start_time = time.time()
        response_time = None
        
        try:
            import requests
            response = requests.get(server_url, timeout=self.timeout)
            response_time = time.time() - start_time
            is_healthy = response.status_code < 500
            
            # Update cache
            self._healthy_servers[server_name] = is_healthy
            self._last_check[server_name] = time.time()
            
            # Store response time if successful
            if is_healthy:
                self._store_response_time(server_name, response_time)
            
            return is_healthy
            
        except ImportError:
            # Fallback without requests library
            try:
                import urllib.request
                import urllib.error
                
                req = urllib.request.Request(server_url)
                urllib.request.urlopen(req, timeout=self.timeout)
                response_time = time.time() - start_time
                
                self._healthy_servers[server_name] = True
                self._last_check[server_name] = time.time()
                self._store_response_time(server_name, response_time)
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
            # Calculate average response times
            avg_response_times = {}
            for server_name, times in self._response_times.items():
                if times:
                    avg_response_times[server_name] = sum(times) / len(times)
            
            return {
                'healthy_servers': dict(self._healthy_servers),
                'last_checks': dict(self._last_check),
                'average_response_times': avg_response_times,
                'recent_response_times': dict(self._response_times),
                'check_interval': self.check_interval,
                'timeout': self.timeout
            }
    
    def _store_response_time(self, server_name: str, response_time: float) -> None:
        """
        Store response time for a server (keeps only recent measurements)
        
        Args:
            server_name: Name of the server
            response_time: Response time in seconds
        """
        with self._check_lock:
            if server_name not in self._response_times:
                self._response_times[server_name] = []
            
            # Add new response time
            self._response_times[server_name].append(response_time)
            
            # Keep only the last 10 measurements to avoid memory growth
            if len(self._response_times[server_name]) > 10:
                self._response_times[server_name] = self._response_times[server_name][-10:]
    
    def get_server_response_time(self, server_name: str) -> Optional[float]:
        """
        Get the average response time for a specific server
        
        Args:
            server_name: Name of the server
            
        Returns:
            Average response time in seconds, or None if no data available
        """
        with self._check_lock:
            times = self._response_times.get(server_name, [])
            if times:
                return sum(times) / len(times)
            return None
    
    def get_all_response_times(self) -> Dict[str, float]:
        """
        Get average response times for all servers
        
        Returns:
            Dictionary mapping server names to average response times
        """
        with self._check_lock:
            result = {}
            for server_name, times in self._response_times.items():
                if times:
                    result[server_name] = sum(times) / len(times)
            return result