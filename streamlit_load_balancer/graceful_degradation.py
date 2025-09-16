"""
Graceful degradation system for handling server capacity overload
"""

import threading
import time
import queue
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass
from enum import Enum
import streamlit as st


class DegradationLevel(Enum):
    """Levels of service degradation"""
    NORMAL = "normal"
    WARNING = "warning"
    DEGRADED = "degraded"
    EMERGENCY = "emergency"


@dataclass
class UserQueueEntry:
    """Entry in the user queue during capacity overload"""
    user_id: str
    timestamp: float
    priority: int = 1  # Higher number = higher priority
    estimated_wait_time: Optional[float] = None


class GracefulDegradationManager:
    """Manages graceful service degradation when servers reach capacity"""
    
    def __init__(self, 
                 max_queue_size: int = 100,
                 queue_timeout: int = 300,
                 degradation_threshold: float = 0.8):
        """
        Initialize graceful degradation manager
        
        Args:
            max_queue_size: Maximum number of users in queue
            queue_timeout: Maximum time user can wait in queue (seconds)
            degradation_threshold: Threshold (0-1) to trigger degradation warnings
        """
        self.max_queue_size = max_queue_size
        self.queue_timeout = queue_timeout
        self.degradation_threshold = degradation_threshold
        
        # Queue management
        self._user_queue = queue.PriorityQueue()
        self._queue_entries: Dict[str, UserQueueEntry] = {}
        self._queue_lock = threading.Lock()
        
        # Degradation state
        self._current_level = DegradationLevel.NORMAL
        self._degradation_start_time = None
        self._emergency_mode_active = False
        
        # Rate limiting
        self._rate_limit_active = False
        self._last_admission_time = 0
        self._admission_interval = 1.0  # seconds between user admissions
        
        # Cleanup thread
        self._cleanup_thread = None
        self._cleanup_running = False
    
    def evaluate_system_state(self, servers: Dict[str, Dict[str, Any]], 
                             server_user_counts: Dict[str, int], 
                             healthy_servers: Dict[str, Dict[str, Any]]) -> DegradationLevel:
        """
        Evaluate current system state and determine degradation level
        
        Args:
            servers: All configured servers
            server_user_counts: Current user count per server
            healthy_servers: Only healthy servers
            
        Returns:
            Current degradation level
        """
        if not servers:
            return DegradationLevel.EMERGENCY
        
        # Calculate system-wide metrics
        total_capacity = sum(server.get('max_users', 100) for server in servers.values())
        total_users = sum(server_user_counts.values())
        healthy_capacity = sum(server.get('max_users', 100) for server in healthy_servers.values())
        
        # Calculate utilization rates
        overall_utilization = total_users / total_capacity if total_capacity > 0 else 1.0
        healthy_utilization = total_users / healthy_capacity if healthy_capacity > 0 else 1.0
        
        # Count servers at capacity
        servers_at_capacity = 0
        for server_name, server_config in servers.items():
            max_users = server_config.get('max_users', 100)
            current_users = server_user_counts.get(server_name, 0)
            if current_users >= max_users:
                servers_at_capacity += 1
        
        # Determine degradation level
        if len(healthy_servers) == 0 or servers_at_capacity == len(servers):
            return DegradationLevel.EMERGENCY
        elif healthy_utilization >= 0.95 or servers_at_capacity >= len(servers) * 0.8:
            return DegradationLevel.DEGRADED
        elif overall_utilization >= self.degradation_threshold or servers_at_capacity >= len(servers) * 0.6:
            return DegradationLevel.WARNING
        else:
            return DegradationLevel.NORMAL
    
    def handle_capacity_exceeded(self, user_id: str, servers: Dict[str, Dict[str, Any]],
                                server_user_counts: Dict[str, int],
                                healthy_servers: Dict[str, Dict[str, Any]]) -> Tuple[bool, str, Optional[str]]:
        """
        Handle user when all servers are at capacity
        
        Args:
            user_id: User attempting to access the system
            servers: All configured servers
            server_user_counts: Current user count per server
            healthy_servers: Only healthy servers
            
        Returns:
            Tuple of (admitted, message, alternative_action)
        """
        # Update degradation level
        self._current_level = self.evaluate_system_state(servers, server_user_counts, healthy_servers)
        
        if self._current_level == DegradationLevel.EMERGENCY:
            return self._handle_emergency_mode(user_id)
        elif self._current_level == DegradationLevel.DEGRADED:
            return self._handle_degraded_mode(user_id, servers, server_user_counts)
        else:
            # Try to find least loaded server even if over capacity
            return self._find_best_available_server(user_id, servers, server_user_counts)
    
    def _handle_emergency_mode(self, user_id: str) -> Tuple[bool, str, Optional[str]]:
        """Handle emergency mode when no servers are available"""
        if not self._emergency_mode_active:
            self._emergency_mode_active = True
            print("EMERGENCY MODE ACTIVATED: All servers unavailable")
        
        # Only admit users to queue if there's space
        if len(self._queue_entries) < self.max_queue_size:
            self._add_user_to_queue(user_id, priority=1)
            queue_position = len(self._queue_entries)
            estimated_wait = queue_position * 30  # Estimate 30 seconds per queue position
            
            message = f"🚨 **Emergency Mode**: All servers are currently unavailable. You've been added to the priority queue at position {queue_position}. Estimated wait time: {estimated_wait // 60}m {estimated_wait % 60}s."
            return False, message, "queue"
        else:
            message = "🚨 **Service Unavailable**: All servers are down and the queue is full. Please try again later."
            return False, message, "retry_later"
    
    def _handle_degraded_mode(self, user_id: str, servers: Dict[str, Dict[str, Any]], 
                             server_user_counts: Dict[str, int]) -> Tuple[bool, str, Optional[str]]:
        """Handle degraded mode with queue management"""
        # Apply rate limiting
        if self._rate_limit_active and time.time() - self._last_admission_time < self._admission_interval:
            self._add_user_to_queue(user_id, priority=2)
            queue_position = len(self._queue_entries)
            estimated_wait = queue_position * 20  # 20 seconds per position in degraded mode
            
            message = f"⚠️ **High Load**: System is experiencing high traffic. You're in queue at position {queue_position}. Estimated wait: {estimated_wait // 60}m {estimated_wait % 60}s."
            return False, message, "queue"
        
        # Try to find a server with slight over-capacity tolerance
        best_server = self._find_least_loaded_server(servers, server_user_counts, tolerance=0.2)
        if best_server:
            self._last_admission_time = time.time()
            message = f"⚠️ **Degraded Service**: Admitted to {best_server}. Service may be slower than usual."
            return True, message, best_server
        else:
            # Add to queue
            self._add_user_to_queue(user_id, priority=2)
            queue_position = len(self._queue_entries)
            estimated_wait = queue_position * 15
            
            message = f"⚠️ **Queue Active**: All servers at capacity. Queue position: {queue_position}. Estimated wait: {estimated_wait // 60}m {estimated_wait % 60}s."
            return False, message, "queue"
    
    def _find_best_available_server(self, user_id: str, servers: Dict[str, Dict[str, Any]], 
                                   server_user_counts: Dict[str, int]) -> Tuple[bool, str, Optional[str]]:
        """Find the best available server with capacity tolerance"""
        # Try normal capacity first
        best_server = self._find_least_loaded_server(servers, server_user_counts, tolerance=0.0)
        if best_server:
            message = f"✅ **Admitted**: Connected to {best_server}."
            return True, message, best_server
        
        # Try with slight over-capacity tolerance
        best_server = self._find_least_loaded_server(servers, server_user_counts, tolerance=0.1)
        if best_server:
            message = f"⚠️ **Warning**: Connected to {best_server}. Server is at high capacity."
            return True, message, best_server
        
        # Add to queue as fallback
        self._add_user_to_queue(user_id, priority=3)
        queue_position = len(self._queue_entries)
        estimated_wait = queue_position * 10
        
        message = f"📋 **Queued**: All servers busy. Queue position: {queue_position}. Estimated wait: {estimated_wait // 60}m {estimated_wait % 60}s."
        return False, message, "queue"
    
    def _find_least_loaded_server(self, servers: Dict[str, Dict[str, Any]], 
                                 server_user_counts: Dict[str, int], 
                                 tolerance: float = 0.0) -> Optional[str]:
        """
        Find the least loaded server within capacity tolerance
        
        Args:
            servers: Available servers
            server_user_counts: Current user counts
            tolerance: Over-capacity tolerance (0.1 = 10% over capacity allowed)
            
        Returns:
            Name of best server or None
        """
        best_server = None
        best_ratio = float('inf')
        
        for server_name, server_config in servers.items():
            max_users = server_config.get('max_users', 100)
            current_users = server_user_counts.get(server_name, 0)
            
            # Calculate utilization ratio with tolerance
            capacity_limit = max_users * (1 + tolerance)
            if current_users < capacity_limit:
                utilization_ratio = current_users / max_users
                if utilization_ratio < best_ratio:
                    best_ratio = utilization_ratio
                    best_server = server_name
        
        return best_server
    
    def _add_user_to_queue(self, user_id: str, priority: int) -> None:
        """Add user to the waiting queue"""
        with self._queue_lock:
            if user_id not in self._queue_entries:
                entry = UserQueueEntry(
                    user_id=user_id,
                    timestamp=time.time(),
                    priority=priority
                )
                self._queue_entries[user_id] = entry
                # Priority queue uses tuple: (priority, timestamp, entry)
                # Lower number = higher priority, so negate priority
                self._user_queue.put((-priority, entry.timestamp, entry))
    
    def process_queue(self, available_capacity: int) -> List[str]:
        """
        Process queue and return users that can be admitted
        
        Args:
            available_capacity: Number of users that can be admitted
            
        Returns:
            List of user IDs to admit
        """
        admitted_users = []
        
        with self._queue_lock:
            for _ in range(min(available_capacity, self._user_queue.qsize())):
                try:
                    priority, timestamp, entry = self._user_queue.get_nowait()
                    
                    # Check if entry hasn't timed out
                    if time.time() - entry.timestamp <= self.queue_timeout:
                        admitted_users.append(entry.user_id)
                        if entry.user_id in self._queue_entries:
                            del self._queue_entries[entry.user_id]
                    else:
                        # Entry timed out, remove from tracking
                        if entry.user_id in self._queue_entries:
                            del self._queue_entries[entry.user_id]
                except queue.Empty:
                    break
        
        return admitted_users
    
    def get_queue_status(self) -> Dict[str, Any]:
        """Get current queue status"""
        with self._queue_lock:
            return {
                'queue_size': len(self._queue_entries),
                'max_queue_size': self.max_queue_size,
                'degradation_level': self._current_level.value,
                'emergency_mode': self._emergency_mode_active,
                'rate_limit_active': self._rate_limit_active,
                'oldest_entry_age': min(
                    (time.time() - entry.timestamp for entry in self._queue_entries.values()), 
                    default=0
                )
            }
    
    def cleanup_expired_entries(self) -> None:
        """Clean up expired queue entries"""
        current_time = time.time()
        expired_users = []
        
        with self._queue_lock:
            for user_id, entry in list(self._queue_entries.items()):
                if current_time - entry.timestamp > self.queue_timeout:
                    expired_users.append(user_id)
                    del self._queue_entries[user_id]
        
        if expired_users:
            print(f"Cleaned up {len(expired_users)} expired queue entries")
    
    def reset_emergency_mode(self) -> None:
        """Reset emergency mode when servers become available"""
        if self._emergency_mode_active:
            self._emergency_mode_active = False
            self._current_level = DegradationLevel.NORMAL
            print("Emergency mode deactivated - servers available")
    
    def start_background_cleanup(self) -> None:
        """Start background cleanup of expired queue entries"""
        if not self._cleanup_running:
            self._cleanup_running = True
            self._cleanup_thread = threading.Thread(target=self._cleanup_loop, daemon=True)
            self._cleanup_thread.start()
    
    def _cleanup_loop(self) -> None:
        """Background cleanup loop"""
        while self._cleanup_running:
            try:
                self.cleanup_expired_entries()
                time.sleep(30)  # Clean up every 30 seconds
            except Exception as e:
                print(f"Error in degradation cleanup loop: {e}")
                time.sleep(5)


def render_degradation_status(degradation_manager: GracefulDegradationManager) -> None:
    """
    Render degradation status in Streamlit
    
    Args:
        degradation_manager: Degradation manager instance
    """
    queue_status = degradation_manager.get_queue_status()
    
    # Status indicator based on degradation level
    level = queue_status['degradation_level']
    if level == DegradationLevel.NORMAL.value:
        st.success("🟢 **System Status**: Normal operation")
    elif level == DegradationLevel.WARNING.value:
        st.warning("🟡 **System Status**: High load detected")
    elif level == DegradationLevel.DEGRADED.value:
        st.warning("🟠 **System Status**: Degraded performance - Queue active")
    elif level == DegradationLevel.EMERGENCY.value:
        st.error("🔴 **System Status**: Emergency mode - All servers unavailable")
    
    # Queue information
    if queue_status['queue_size'] > 0:
        col1, col2 = st.columns(2)
        with col1:
            st.metric(
                label="Users in Queue",
                value=queue_status['queue_size'],
                delta=f"Max: {queue_status['max_queue_size']}"
            )
        with col2:
            oldest_age = queue_status['oldest_entry_age']
            st.metric(
                label="Longest Wait Time",
                value=f"{int(oldest_age // 60)}m {int(oldest_age % 60)}s",
                delta="Active queue"
            )