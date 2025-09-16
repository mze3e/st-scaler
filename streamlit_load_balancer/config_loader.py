import os
import sys
from typing import Dict, Any, Optional

# Handle different Python versions for TOML parsing
if sys.version_info >= (3, 11):
    import tomllib
    def load_toml(file_path: str) -> Dict[str, Any]:
        with open(file_path, 'rb') as f:
            return tomllib.load(f)
else:
    try:
        import toml
        def load_toml(file_path: str) -> Dict[str, Any]:
            with open(file_path, 'r') as f:
                return toml.load(f)
    except ImportError:
        def load_toml(file_path: str) -> Dict[str, Any]:
            raise ImportError("TOML library not available. Please install 'toml' package for Python < 3.11")

class ConfigLoader:
    """Load and validate configuration for load balancing"""
    
    def __init__(self):
        self._config_cache: Dict[str, Dict[str, Any]] = {}
        self._config_timestamps: Dict[str, float] = {}
    
    def load_config(self, config_file: str) -> Optional[Dict[str, Any]]:
        """
        Load configuration from TOML file with caching
        
        Args:
            config_file: Path to TOML configuration file
            
        Returns:
            Configuration dictionary or None if failed
        """
        
        # Check if file exists
        if not os.path.exists(config_file):
            print(f"Configuration file not found: {config_file}")
            return None
        
        # Check if config needs reloading
        file_mtime = os.path.getmtime(config_file)
        if (config_file in self._config_cache and 
            config_file in self._config_timestamps and
            self._config_timestamps[config_file] >= file_mtime):
            return self._config_cache[config_file]
        
        try:
            config = load_toml(config_file)
            
            # Validate configuration
            validated_config = self._validate_config(config)
            if validated_config:
                # Cache the configuration
                self._config_cache[config_file] = validated_config
                self._config_timestamps[config_file] = file_mtime
                return validated_config
            
        except Exception as e:
            print(f"Error loading configuration from {config_file}: {e}")
            return None
        
        return None
    
    def _validate_config(self, config: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Validate configuration structure and contents
        
        Args:
            config: Raw configuration dictionary
            
        Returns:
            Validated configuration or None if invalid
        """
        
        try:
            # Ensure required sections exist
            if 'current_server' not in config:
                print("Configuration missing 'current_server' section")
                return None
            
            if 'servers' not in config:
                print("Configuration missing 'servers' section")
                return None
            
            # Validate current server settings
            current_server = config['current_server']
            required_current_fields = ['name', 'max_users']
            
            for field in required_current_fields:
                if field not in current_server:
                    print(f"Current server missing required field: {field}")
                    return None
            
            # Validate server endpoints
            servers = config['servers']
            current_server_name = current_server['name']
            
            if current_server_name not in servers:
                print(f"Current server '{current_server_name}' not found in servers list")
                return None
            
            # Validate each server configuration
            for server_name, server_config in servers.items():
                if 'url' not in server_config:
                    print(f"Server '{server_name}' missing required 'url' field")
                    return None
                
                # Ensure URL is properly formatted (allow relative URLs for demo)
                url = server_config['url']
                if not (url.startswith(('http://', 'https://')) or url.startswith('/') or url.startswith('?')):
                    print(f"Server '{server_name}' URL must start with http://, https://, /, or ? for demo purposes")
                    return None
            
            # Add derived fields
            config['current_server_name'] = current_server_name
            
            return config
            
        except Exception as e:
            print(f"Configuration validation error: {e}")
            return None
    
    def get_server_list(self, config: Dict[str, Any]) -> list:
        """Get list of available servers"""
        return list(config.get('servers', {}).keys())
    
    def get_fallback_servers(self, config: Dict[str, Any]) -> list:
        """Get list of fallback servers (excluding current server)"""
        current_server = config.get('current_server_name', '')
        all_servers = self.get_server_list(config)
        return [server for server in all_servers if server != current_server]
