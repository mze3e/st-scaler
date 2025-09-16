import threading
import time
from typing import Dict, Set, Any
from collections import defaultdict

class UserTracker:
    """Thread-safe user tracking for load balancing"""
    
    def __init__(self):
        self._active_users: Dict[str, float] = {}
        self._user_server_mapping: Dict[str, str] = {}  # user_id -> server_name
        self._server_user_counts: Dict[str, int] = defaultdict(int)  # server_name -> user_count
        self._lock = threading.Lock()
        self._cleanup_running = False
        self._cleanup_thread_started = False
    
    def register_user(self, user_id: str, server_name: str = None) -> None:
        """Register a new user or update existing user timestamp"""
        with self._lock:
            self._active_users[user_id] = time.time()
            # Assign to default server if not specified
            if server_name and user_id not in self._user_server_mapping:
                self.assign_user_to_server(user_id, server_name)
    
    def update_heartbeat(self, user_id: str) -> None:
        """Update user's last activity timestamp"""
        with self._lock:
            if user_id in self._active_users:
                self._active_users[user_id] = time.time()
    
    def remove_user(self, user_id: str) -> None:
        """Remove a user from active tracking"""
        with self._lock:
            self._active_users.pop(user_id, None)
            # Remove from server mapping and update counts
            if user_id in self._user_server_mapping:
                server_name = self._user_server_mapping[user_id]
                del self._user_server_mapping[user_id]
                if self._server_user_counts[server_name] > 0:
                    self._server_user_counts[server_name] -= 1
    
    def get_active_user_count(self) -> int:
        """Get current count of active users"""
        with self._lock:
            return len(self._active_users)
    
    def get_active_users(self) -> Set[str]:
        """Get set of active user IDs"""
        with self._lock:
            return set(self._active_users.keys())
    
    def cleanup_inactive_users(self, timeout: int = 300) -> None:
        """
        Continuously cleanup inactive users based on timeout
        
        Args:
            timeout: Time in seconds after which a user is considered inactive
        """
        if self._cleanup_running:
            return
        
        self._cleanup_running = True
        
        try:
            while True:
                current_time = time.time()
                inactive_users = []
                
                with self._lock:
                    for user_id, last_activity in list(self._active_users.items()):
                        if current_time - last_activity > timeout:
                            inactive_users.append(user_id)
                
                # Remove inactive users
                if inactive_users:
                    with self._lock:
                        for user_id in inactive_users:
                            self._active_users.pop(user_id, None)
                            # Also remove from server mapping
                            if user_id in self._user_server_mapping:
                                server_name = self._user_server_mapping[user_id]
                                del self._user_server_mapping[user_id]
                                if self._server_user_counts[server_name] > 0:
                                    self._server_user_counts[server_name] -= 1
                    print(f"Cleaned up {len(inactive_users)} inactive users")
                
                # Sleep before next cleanup cycle - shorter for demo
                time.sleep(10)  # Check every 10 seconds for more responsive cleanup
                
        except Exception as e:
            print(f"Error in cleanup thread: {e}")
        finally:
            self._cleanup_running = False
    
    def get_user_stats(self) -> Dict[str, Any]:
        """Get statistics about active users"""
        with self._lock:
            current_time = time.time()
            stats = {
                'total_active': len(self._active_users),
                'user_sessions': {}
            }
            
            for user_id, last_activity in self._active_users.items():
                stats['user_sessions'][user_id] = {
                    'last_activity': last_activity,
                    'seconds_since_activity': current_time - last_activity
                }
            
            # Add per-server statistics
            stats['server_user_counts'] = dict(self._server_user_counts)
            stats['user_server_mapping'] = dict(self._user_server_mapping)
            
            return stats
    
    def assign_user_to_server(self, user_id: str, server_name: str) -> None:
        """Assign a user to a specific server"""
        with self._lock:
            # Remove from previous server if assigned
            if user_id in self._user_server_mapping:
                old_server = self._user_server_mapping[user_id]
                if self._server_user_counts[old_server] > 0:
                    self._server_user_counts[old_server] -= 1
            
            # Assign to new server
            self._user_server_mapping[user_id] = server_name
            self._server_user_counts[server_name] += 1
    
    def get_server_user_count(self, server_name: str) -> int:
        """Get the number of users assigned to a specific server"""
        with self._lock:
            return self._server_user_counts.get(server_name, 0)
    
    def get_user_server(self, user_id: str) -> str:
        """Get the server assigned to a specific user"""
        with self._lock:
            return self._user_server_mapping.get(user_id)
    
    def get_all_server_counts(self) -> Dict[str, int]:
        """Get user counts for all servers"""
        with self._lock:
            return dict(self._server_user_counts)
    
    def reassign_users_from_server(self, from_server: str, to_server: str) -> int:
        """Reassign all users from one server to another. Returns number of users reassigned."""
        with self._lock:
            reassigned_count = 0
            users_to_reassign = []
            
            # Find users assigned to the source server
            for user_id, server_name in self._user_server_mapping.items():
                if server_name == from_server:
                    users_to_reassign.append(user_id)
            
            # Reassign them to the target server
            for user_id in users_to_reassign:
                self._user_server_mapping[user_id] = to_server
                reassigned_count += 1
            
            # Update server counts
            if reassigned_count > 0:
                self._server_user_counts[from_server] = 0
                self._server_user_counts[to_server] += reassigned_count
            
            return reassigned_count
