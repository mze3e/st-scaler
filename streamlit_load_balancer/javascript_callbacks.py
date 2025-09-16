"""
Custom JavaScript redirection callbacks and error handling for load balancer
"""

from typing import Dict, List, Any, Optional
import json
import streamlit as st


class JavaScriptCallbackManager:
    """Manages custom JavaScript callbacks for load balancer redirections and errors"""
    
    def __init__(self):
        self.default_callbacks = {
            'before_redirect': None,
            'after_redirect': None,
            'on_error': None,
            'on_loading': None,
            'on_queue': None,
            'on_capacity_exceeded': None
        }
        self.custom_callbacks = {}
        self.error_pages = {}
    
    def register_callback(self, event_type: str, callback_function: str) -> None:
        """
        Register a custom JavaScript callback for specific events
        
        Args:
            event_type: Type of event (e.g., 'before_redirect', 'on_error')
            callback_function: JavaScript function as string
        """
        if event_type in self.default_callbacks:
            self.custom_callbacks[event_type] = callback_function
        else:
            raise ValueError(f"Unknown event type: {event_type}")
    
    def register_error_page(self, error_type: str, html_content: str) -> None:
        """
        Register custom error page HTML content
        
        Args:
            error_type: Type of error (e.g., 'server_unavailable', 'timeout')
            html_content: Custom HTML content for error page
        """
        self.error_pages[error_type] = html_content
    
    def generate_redirect_script(self, redirect_url: str, redirect_data: Dict[str, Any]) -> str:
        """
        Generate JavaScript redirect script with custom callbacks
        
        Args:
            redirect_url: URL to redirect to
            redirect_data: Additional data about the redirect
            
        Returns:
            Complete JavaScript code for handling redirect
        """
        # Prepare redirect context
        context = {
            'redirect_url': redirect_url,
            'timestamp': redirect_data.get('timestamp'),
            'user_id': redirect_data.get('user_id'),
            'server_name': redirect_data.get('server_name'),
            'load_balancing_strategy': redirect_data.get('strategy'),
            'reason': redirect_data.get('reason', 'capacity_exceeded')
        }
        
        # Build JavaScript components
        before_redirect_js = self.custom_callbacks.get('before_redirect', '')
        after_redirect_js = self.custom_callbacks.get('after_redirect', '')
        on_error_js = self.custom_callbacks.get('on_error', self._get_default_error_handler())
        on_loading_js = self.custom_callbacks.get('on_loading', self._get_default_loading_handler())
        
        # Create complete redirect script
        script = f"""
        <script>
        (function() {{
            // Load balancer redirect context
            const redirectContext = {json.dumps(context)};
            
            // Custom callback functions
            const beforeRedirect = {before_redirect_js or 'function(context) { return true; }'};
            const afterRedirect = {after_redirect_js or 'function(context) { }'};
            const onError = {on_error_js};
            const onLoading = {on_loading_js};
            
            // Main redirect function
            function performRedirect() {{
                try {{
                    // Show loading if enabled
                    if (onLoading && typeof onLoading === 'function') {{
                        onLoading(redirectContext, 'start');
                    }}
                    
                    // Call before redirect callback
                    if (beforeRedirect && typeof beforeRedirect === 'function') {{
                        const shouldProceed = beforeRedirect(redirectContext);
                        if (!shouldProceed) {{
                            console.log('Redirect cancelled by before_redirect callback');
                            return;
                        }}
                    }}
                    
                    // Store redirect info in session storage
                    sessionStorage.setItem('loadbalancer_redirect_context', JSON.stringify(redirectContext));
                    
                    // Perform the redirect
                    console.log('Load balancer redirecting to:', redirectContext.redirect_url);
                    window.location.href = redirectContext.redirect_url;
                    
                }} catch (error) {{
                    console.error('Load balancer redirect error:', error);
                    if (onError && typeof onError === 'function') {{
                        onError(error, redirectContext);
                    }}
                }}
            }}
            
            // Check if we just arrived from a redirect
            function handleRedirectComplete() {{
                const storedContext = sessionStorage.getItem('loadbalancer_redirect_context');
                if (storedContext) {{
                    try {{
                        const context = JSON.parse(storedContext);
                        sessionStorage.removeItem('loadbalancer_redirect_context');
                        
                        // Call after redirect callback
                        if (afterRedirect && typeof afterRedirect === 'function') {{
                            afterRedirect(context);
                        }}
                        
                        console.log('Load balancer redirect completed successfully');
                    }} catch (error) {{
                        console.error('Error handling redirect completion:', error);
                    }}
                }}
            }}
            
            // Initialize redirect handling
            if (redirectContext.redirect_url) {{
                // Delay redirect slightly to allow UI updates
                setTimeout(performRedirect, {redirect_data.get('delay', 2000)});
            }} else {{
                // Check if we just completed a redirect
                handleRedirectComplete();
            }}
        }})();
        </script>
        """
        
        return script
    
    def generate_error_handler_script(self, error_type: str, error_data: Dict[str, Any]) -> str:
        """
        Generate JavaScript error handling script
        
        Args:
            error_type: Type of error that occurred
            error_data: Error details and context
            
        Returns:
            JavaScript error handling code
        """
        error_context = {
            'error_type': error_type,
            'error_data': error_data,
            'timestamp': error_data.get('timestamp'),
            'user_id': error_data.get('user_id')
        }
        
        on_error_js = self.custom_callbacks.get('on_error', self._get_default_error_handler())
        
        script = f"""
        <script>
        (function() {{
            const errorContext = {json.dumps(error_context)};
            const onError = {on_error_js};
            
            // Handle the error
            try {{
                if (onError && typeof onError === 'function') {{
                    onError(errorContext.error_type, errorContext);
                }}
            }} catch (callbackError) {{
                console.error('Error in custom error callback:', callbackError);
                // Fallback to default error handling
                alert('Service temporarily unavailable. Please try again later.');
            }}
        }})();
        </script>
        """
        
        return script
    
    def generate_queue_status_script(self, queue_data: Dict[str, Any]) -> str:
        """
        Generate JavaScript for queue status handling
        
        Args:
            queue_data: Queue status information
            
        Returns:
            JavaScript queue handling code
        """
        queue_context = {
            'queue_position': queue_data.get('position'),
            'estimated_wait_time': queue_data.get('estimated_wait'),
            'queue_size': queue_data.get('size'),
            'timestamp': queue_data.get('timestamp')
        }
        
        on_queue_js = self.custom_callbacks.get('on_queue', self._get_default_queue_handler())
        
        script = f"""
        <script>
        (function() {{
            const queueContext = {json.dumps(queue_context)};
            const onQueue = {on_queue_js};
            
            // Handle queue status
            try {{
                if (onQueue && typeof onQueue === 'function') {{
                    onQueue(queueContext);
                }}
                
                // Auto-refresh for queue updates
                setTimeout(function() {{
                    if (queueContext.queue_position > 0) {{
                        window.location.reload();
                    }}
                }}, 10000); // Refresh every 10 seconds
                
            }} catch (error) {{
                console.error('Error in queue status handling:', error);
            }}
        }})();
        </script>
        """
        
        return script
    
    def _get_default_error_handler(self) -> str:
        """Get default JavaScript error handler"""
        return '''
        function(errorType, context) {
            console.log('Load balancer error:', errorType, context);
            
            let message = 'Service temporarily unavailable.';
            let actions = [];
            
            switch(errorType) {
                case 'server_unavailable':
                    message = 'All servers are currently unavailable. Please try again in a few minutes.';
                    actions = ['retry', 'contact_support'];
                    break;
                case 'capacity_exceeded':
                    message = 'System is at full capacity. You have been added to the queue.';
                    actions = ['wait', 'try_later'];
                    break;
                case 'timeout':
                    message = 'Request timed out. Please check your connection and try again.';
                    actions = ['retry', 'refresh'];
                    break;
                case 'redirect_failed':
                    message = 'Unable to redirect to available server. Please refresh the page.';
                    actions = ['refresh', 'contact_support'];
                    break;
                default:
                    actions = ['retry', 'refresh'];
            }
            
            // Create error display
            const errorDiv = document.createElement('div');
            errorDiv.id = 'loadbalancer-error';
            errorDiv.style.cssText = `
                position: fixed;
                top: 20px;
                right: 20px;
                background: #ff4444;
                color: white;
                padding: 15px 20px;
                border-radius: 5px;
                box-shadow: 0 4px 12px rgba(0,0,0,0.15);
                z-index: 10000;
                max-width: 400px;
                font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'Roboto', sans-serif;
            `;
            
            errorDiv.innerHTML = `
                <div style="font-weight: bold; margin-bottom: 8px;">⚠️ Service Alert</div>
                <div style="margin-bottom: 12px;">${message}</div>
                <div>
                    ${actions.includes('retry') ? '<button onclick="window.location.reload()" style="margin-right: 10px; padding: 5px 10px; background: rgba(255,255,255,0.2); border: 1px solid rgba(255,255,255,0.3); color: white; border-radius: 3px; cursor: pointer;">Retry</button>' : ''}
                    ${actions.includes('refresh') ? '<button onclick="window.location.reload()" style="margin-right: 10px; padding: 5px 10px; background: rgba(255,255,255,0.2); border: 1px solid rgba(255,255,255,0.3); color: white; border-radius: 3px; cursor: pointer;">Refresh</button>' : ''}
                    <button onclick="document.getElementById('loadbalancer-error').remove()" style="padding: 5px 10px; background: rgba(255,255,255,0.2); border: 1px solid rgba(255,255,255,0.3); color: white; border-radius: 3px; cursor: pointer;">Dismiss</button>
                </div>
            `;
            
            // Remove any existing error display
            const existing = document.getElementById('loadbalancer-error');
            if (existing) existing.remove();
            
            // Add to page
            document.body.appendChild(errorDiv);
            
            // Auto-dismiss after 30 seconds
            setTimeout(() => {
                if (document.getElementById('loadbalancer-error')) {
                    document.getElementById('loadbalancer-error').remove();
                }
            }, 30000);
        }
        '''
    
    def _get_default_loading_handler(self) -> str:
        """Get default JavaScript loading handler"""
        return '''
        function(context, phase) {
            if (phase === 'start') {
                // Create loading overlay
                const loadingDiv = document.createElement('div');
                loadingDiv.id = 'loadbalancer-loading';
                loadingDiv.style.cssText = `
                    position: fixed;
                    top: 0;
                    left: 0;
                    width: 100%;
                    height: 100%;
                    background: rgba(0, 0, 0, 0.7);
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    z-index: 9999;
                    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'Roboto', sans-serif;
                `;
                
                loadingDiv.innerHTML = `
                    <div style="background: white; padding: 30px 40px; border-radius: 10px; text-align: center; box-shadow: 0 10px 30px rgba(0,0,0,0.3);">
                        <div style="font-size: 18px; font-weight: bold; margin-bottom: 15px;">⚖️ Load Balancer</div>
                        <div style="font-size: 14px; color: #666; margin-bottom: 20px;">Redirecting to available server...</div>
                        <div style="width: 40px; height: 40px; border: 4px solid #f3f3f3; border-top: 4px solid #3498db; border-radius: 50%; animation: spin 1s linear infinite; margin: 0 auto;"></div>
                        <style>
                            @keyframes spin {
                                0% { transform: rotate(0deg); }
                                100% { transform: rotate(360deg); }
                            }
                        </style>
                    </div>
                `;
                
                document.body.appendChild(loadingDiv);
            }
        }
        '''
    
    def _get_default_queue_handler(self) -> str:
        """Get default JavaScript queue status handler"""
        return '''
        function(context) {
            console.log('Queue status:', context);
            
            // Update page title with queue position
            if (context.queue_position > 0) {
                document.title = `Queue Position ${context.queue_position} - Load Balancer`;
            }
            
            // Show queue status notification
            const queueDiv = document.createElement('div');
            queueDiv.id = 'loadbalancer-queue';
            queueDiv.style.cssText = `
                position: fixed;
                bottom: 20px;
                left: 20px;
                background: #2196f3;
                color: white;
                padding: 15px 20px;
                border-radius: 5px;
                box-shadow: 0 4px 12px rgba(0,0,0,0.15);
                z-index: 10000;
                max-width: 350px;
                font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'Roboto', sans-serif;
            `;
            
            const waitMinutes = Math.floor(context.estimated_wait_time / 60);
            const waitSeconds = context.estimated_wait_time % 60;
            const waitTimeStr = waitMinutes > 0 ? `${waitMinutes}m ${waitSeconds}s` : `${waitSeconds}s`;
            
            queueDiv.innerHTML = `
                <div style="font-weight: bold; margin-bottom: 8px;">📋 In Queue</div>
                <div style="margin-bottom: 5px;">Position: ${context.queue_position} of ${context.queue_size}</div>
                <div style="font-size: 12px; opacity: 0.9;">Estimated wait: ${waitTimeStr}</div>
            `;
            
            // Remove existing queue notification
            const existing = document.getElementById('loadbalancer-queue');
            if (existing) existing.remove();
            
            document.body.appendChild(queueDiv);
        }
        '''


def create_callback_interface(callback_manager: JavaScriptCallbackManager) -> str:
    """
    Create a JavaScript interface for users to register custom callbacks
    
    Args:
        callback_manager: The callback manager instance
        
    Returns:
        JavaScript code that provides the callback registration interface
    """
    return """
    <script>
    // Load Balancer JavaScript API
    window.LoadBalancer = window.LoadBalancer || {
        // Register custom callbacks
        onBeforeRedirect: function(callback) {
            this._callbacks = this._callbacks || {};
            this._callbacks.before_redirect = callback;
        },
        
        onAfterRedirect: function(callback) {
            this._callbacks = this._callbacks || {};
            this._callbacks.after_redirect = callback;
        },
        
        onError: function(callback) {
            this._callbacks = this._callbacks || {};
            this._callbacks.on_error = callback;
        },
        
        onLoading: function(callback) {
            this._callbacks = this._callbacks || {};
            this._callbacks.on_loading = callback;
        },
        
        onQueue: function(callback) {
            this._callbacks = this._callbacks || {};
            this._callbacks.on_queue = callback;
        },
        
        // Utility functions
        getCurrentContext: function() {
            const stored = sessionStorage.getItem('loadbalancer_redirect_context');
            return stored ? JSON.parse(stored) : null;
        },
        
        getQueueStatus: function() {
            // This would be populated by the component when queue is active
            return window.loadBalancerQueueStatus || null;
        },
        
        // Manual retry function
        retry: function() {
            window.location.reload();
        }
    };
    
    // Auto-initialize callback tracking
    window.LoadBalancer._callbacks = {};
    
    console.log('Load Balancer JavaScript API initialized');
    </script>
    """


def render_custom_callbacks(callback_manager: JavaScriptCallbackManager, 
                           action_type: str, 
                           action_data: Dict[str, Any]) -> None:
    """
    Render appropriate custom callbacks based on action type using components.html for proper JavaScript injection
    
    Args:
        callback_manager: JavaScript callback manager
        action_type: Type of action ('redirect', 'error', 'queue')
        action_data: Data related to the action
    """
    import streamlit.components.v1 as components
    
    if action_type == 'redirect':
        redirect_script = callback_manager.generate_redirect_script(
            action_data.get('redirect_url', ''),
            action_data
        )
        components.html(redirect_script, height=0)
        
    elif action_type == 'error':
        error_script = callback_manager.generate_error_handler_script(
            action_data.get('error_type', 'unknown'),
            action_data
        )
        components.html(error_script, height=0)
        
    elif action_type == 'queue':
        queue_script = callback_manager.generate_queue_status_script(action_data)
        components.html(queue_script, height=0)