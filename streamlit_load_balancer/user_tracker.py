import threading
import time
from typing import Dict, Set, Any
from collections import defaultdict

class UserTracker:
    """Thread-safe user tracking for load balancing"""
    
    def __init__(self):
        self._active_users: Dict[str, float] = {}
        self._lock = threading.Lock()
        self._cleanup_running = False
        self._cleanup_thread_started = False
    
    def register_user(self, user_id: str) -> None:
        """Register a new user or update existing user timestamp"""
        with self._lock:
            self._active_users[user_id] = time.time()
    
    def update_heartbeat(self, user_id: str) -> None:
        """Update user's last activity timestamp"""
        with self._lock:
            if user_id in self._active_users:
                self._active_users[user_id] = time.time()
    
    def remove_user(self, user_id: str) -> None:
        """Remove a user from active tracking"""
        with self._lock:
            self._active_users.pop(user_id, None)
    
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
            
            return stats
