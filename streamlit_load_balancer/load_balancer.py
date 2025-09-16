"""
Load balancing algorithms for distributing users across servers
"""

import threading
import time
from typing import Dict, List, Optional, Any, Tuple
from abc import ABC, abstractmethod
import random


class LoadBalancingStrategy(ABC):
    """Abstract base class for load balancing strategies"""
    
    def __init__(self):
        self._lock = threading.Lock()
    
    @abstractmethod
    def select_server(self, servers: Dict[str, Dict[str, Any]], current_server: Optional[str] = None) -> Optional[str]:
        """
        Select the best server based on the algorithm
        
        Args:
            servers: Dictionary of available healthy servers
            current_server: Name of current server to exclude from selection
            
        Returns:
            Name of selected server, or None if no suitable server found
        """
        pass
    
    @abstractmethod
    def update_server_stats(self, server_name: str, user_count: int, response_time: Optional[float] = None) -> None:
        """
        Update server statistics for load balancing decisions
        
        Args:
            server_name: Name of the server
            user_count: Current user count on the server
            response_time: Recent response time (optional)
        """
        pass


class RoundRobinStrategy(LoadBalancingStrategy):
    """Simple round-robin load balancing"""
    
    def __init__(self):
        super().__init__()
        self._current_index = 0
    
    def select_server(self, servers: Dict[str, Dict[str, Any]], current_server: Optional[str] = None) -> Optional[str]:
        """Select next server in round-robin order"""
        with self._lock:
            available_servers = [name for name in servers.keys() if name != current_server]
            
            if not available_servers:
                return None
            
            # Select next server in round-robin fashion
            selected_server = available_servers[self._current_index % len(available_servers)]
            self._current_index += 1
            
            return selected_server
    
    def update_server_stats(self, server_name: str, user_count: int, response_time: Optional[float] = None) -> None:
        """Round-robin doesn't need server stats updates"""
        pass


class WeightedRoundRobinStrategy(LoadBalancingStrategy):
    """Weighted round-robin based on server capacity and weights"""
    
    def __init__(self):
        super().__init__()
        self._current_weights = {}
        self._effective_weights = {}
    
    def select_server(self, servers: Dict[str, Dict[str, Any]], current_server: Optional[str] = None) -> Optional[str]:
        """Select server based on weighted round-robin algorithm"""
        with self._lock:
            available_servers = {name: config for name, config in servers.items() if name != current_server}
            
            if not available_servers:
                return None
            
            # Initialize weights if needed
            for server_name, server_config in available_servers.items():
                weight = server_config.get('weight', 1)
                if server_name not in self._current_weights:
                    self._current_weights[server_name] = 0
                if server_name not in self._effective_weights:
                    self._effective_weights[server_name] = weight
            
            # Find server with highest current weight
            best_server = None
            max_weight = -1
            
            total_weight = sum(available_servers[name].get('weight', 1) for name in available_servers)
            
            for server_name in available_servers:
                server_weight = available_servers[server_name].get('weight', 1)
                self._current_weights[server_name] += server_weight
                
                if self._current_weights[server_name] > max_weight:
                    max_weight = self._current_weights[server_name]
                    best_server = server_name
            
            # Reduce the weight of selected server
            if best_server:
                self._current_weights[best_server] -= total_weight
            
            return best_server
    
    def update_server_stats(self, server_name: str, user_count: int, response_time: Optional[float] = None) -> None:
        """Update server statistics (could be used to adjust weights dynamically)"""
        pass


class LeastConnectionsStrategy(LoadBalancingStrategy):
    """Load balancing based on least number of active connections"""
    
    def __init__(self):
        super().__init__()
        self._connection_counts = {}
        self._last_updated = {}
    
    def select_server(self, servers: Dict[str, Dict[str, Any]], current_server: Optional[str] = None) -> Optional[str]:
        """Select server with least number of connections"""
        with self._lock:
            available_servers = {name: config for name, config in servers.items() if name != current_server}
            
            if not available_servers:
                return None
            
            # Find server with least connections
            best_server = None
            min_connections = float('inf')
            
            for server_name, server_config in available_servers.items():
                # Get connection count (default to 0 if not tracked)
                connections = self._connection_counts.get(server_name, 0)
                
                # Consider server capacity/weight as well
                max_capacity = server_config.get('max_users', 100)
                weight = server_config.get('weight', 1.0)
                
                # Calculate weighted connection ratio
                connection_ratio = connections / max_capacity if max_capacity > 0 else connections
                weighted_ratio = connection_ratio / weight if weight > 0 else connection_ratio
                
                if weighted_ratio < min_connections:
                    min_connections = weighted_ratio
                    best_server = server_name
            
            return best_server
    
    def update_server_stats(self, server_name: str, user_count: int, response_time: Optional[float] = None) -> None:
        """Update connection count for server"""
        with self._lock:
            self._connection_counts[server_name] = user_count
            self._last_updated[server_name] = time.time()


class AdaptiveStrategy(LoadBalancingStrategy):
    """Adaptive load balancing considering multiple factors"""
    
    def __init__(self):
        super().__init__()
        self._server_metrics = {}
        self._response_times = {}
    
    def select_server(self, servers: Dict[str, Dict[str, Any]], current_server: Optional[str] = None) -> Optional[str]:
        """Select server based on adaptive algorithm considering multiple factors"""
        with self._lock:
            available_servers = {name: config for name, config in servers.items() if name != current_server}
            
            if not available_servers:
                return None
            
            # Calculate score for each server
            best_server = None
            best_score = -1
            
            for server_name, server_config in available_servers.items():
                # Get server metrics
                metrics = self._server_metrics.get(server_name, {})
                user_count = metrics.get('user_count', 0)
                max_capacity = server_config.get('max_users', 100)
                weight = server_config.get('weight', 1.0)
                avg_response_time = self._get_avg_response_time(server_name)
                
                # Calculate capacity utilization (0-1)
                utilization = user_count / max_capacity if max_capacity > 0 else 0
                
                # Calculate response time factor (lower is better)
                response_factor = 1.0 / (avg_response_time + 0.1) if avg_response_time > 0 else 1.0
                
                # Calculate composite score (higher is better)
                # Score considers: weight, available capacity, response time
                available_capacity = max(0, 1 - utilization)
                score = weight * available_capacity * response_factor
                
                if score > best_score:
                    best_score = score
                    best_server = server_name
            
            return best_server
    
    def _get_avg_response_time(self, server_name: str) -> float:
        """Get average response time for server"""
        response_times = self._response_times.get(server_name, [])
        if not response_times:
            return 0.0
        
        # Keep only recent response times (last 10)
        recent_times = response_times[-10:]
        return sum(recent_times) / len(recent_times)
    
    def update_server_stats(self, server_name: str, user_count: int, response_time: Optional[float] = None) -> None:
        """Update comprehensive server statistics"""
        with self._lock:
            if server_name not in self._server_metrics:
                self._server_metrics[server_name] = {}
            
            self._server_metrics[server_name]['user_count'] = user_count
            self._server_metrics[server_name]['last_updated'] = time.time()
            
            if response_time is not None:
                if server_name not in self._response_times:
                    self._response_times[server_name] = []
                
                self._response_times[server_name].append(response_time)
                
                # Keep only recent response times
                if len(self._response_times[server_name]) > 20:
                    self._response_times[server_name] = self._response_times[server_name][-10:]


class LoadBalancer:
    """Main load balancer with configurable strategies"""
    
    STRATEGIES = {
        'round_robin': RoundRobinStrategy,
        'weighted_round_robin': WeightedRoundRobinStrategy,
        'least_connections': LeastConnectionsStrategy,
        'adaptive': AdaptiveStrategy
    }
    
    def __init__(self, strategy: str = 'round_robin'):
        """
        Initialize load balancer with specified strategy
        
        Args:
            strategy: Load balancing strategy name
        """
        if strategy not in self.STRATEGIES:
            raise ValueError(f"Unknown strategy: {strategy}. Available: {list(self.STRATEGIES.keys())}")
        
        self.strategy_name = strategy
        self.strategy = self.STRATEGIES[strategy]()
        self._lock = threading.Lock()
    
    def select_server(self, servers: Dict[str, Dict[str, Any]], current_server: Optional[str] = None) -> Optional[Tuple[str, Dict[str, Any]]]:
        """
        Select the best server for load balancing
        
        Args:
            servers: Dictionary of available healthy servers
            current_server: Current server name to exclude
            
        Returns:
            Tuple of (server_name, server_config) or None
        """
        if not servers:
            return None
        
        selected_server_name = self.strategy.select_server(servers, current_server)
        
        if selected_server_name and selected_server_name in servers:
            return selected_server_name, servers[selected_server_name]
        
        return None
    
    def update_server_stats(self, server_name: str, user_count: int, response_time: Optional[float] = None) -> None:
        """Update server statistics"""
        self.strategy.update_server_stats(server_name, user_count, response_time)
    
    def get_strategy_info(self) -> Dict[str, Any]:
        """Get information about current load balancing strategy"""
        return {
            'strategy_name': self.strategy_name,
            'available_strategies': list(self.STRATEGIES.keys()),
            'strategy_class': self.strategy.__class__.__name__
        }