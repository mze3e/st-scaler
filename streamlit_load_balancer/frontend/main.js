/**
 * Streamlit Load Balancer Component Frontend
 */

class LoadBalancerComponent {
    constructor() {
        this.heartbeatInterval = null;
        this.data = null;
        this.isRedirecting = false;
        
        // Initialize Streamlit component
        window.Streamlit.setComponentReady();
        window.Streamlit.setFrameHeight(120);
        
        // Listen for data from Python
        window.Streamlit.onDataChanged = (data) => {
            this.handleDataUpdate(data);
        };
    }
    
    handleDataUpdate(data) {
        try {
            this.data = JSON.parse(data.args.data);
            this.updateDisplay();
            this.setupHeartbeat();
            this.checkRedirection();
        } catch (error) {
            console.error('Error parsing component data:', error);
        }
    }
    
    updateDisplay() {
        const statusDisplay = document.getElementById('status-display');
        const currentUsers = this.data.current_users || 0;
        const maxUsers = this.data.max_users || 100;
        const utilizationPercent = Math.round((currentUsers / maxUsers) * 100);
        
        // Update status based on utilization
        statusDisplay.className = 'load-balancer-status';
        
        if (utilizationPercent >= 90) {
            statusDisplay.classList.add('status-critical');
        } else if (utilizationPercent >= 70) {
            statusDisplay.classList.add('status-warning');
        } else {
            statusDisplay.classList.add('status-active');
        }
        
        // Update content
        statusDisplay.innerHTML = `
            <div class="user-count">
                Active Users: ${currentUsers} / ${maxUsers} (${utilizationPercent}%)
            </div>
            <div style="font-size: 12px; color: #666; margin-top: 4px;">
                User ID: ${this.data.user_id}
            </div>
        `;
    }
    
    setupHeartbeat() {
        // Clear existing heartbeat
        if (this.heartbeatInterval) {
            clearInterval(this.heartbeatInterval);
        }
        
        // Setup new heartbeat
        const interval = this.data.heartbeat_interval || 30000;
        this.heartbeatInterval = setInterval(() => {
            this.sendHeartbeat();
        }, interval);
        
        // Send initial heartbeat
        this.sendHeartbeat();
    }
    
    sendHeartbeat() {
        if (!this.isRedirecting) {
            window.Streamlit.setComponentValue({
                type: 'heartbeat',
                user_id: this.data.user_id,
                timestamp: Date.now()
            });
        }
    }
    
    checkRedirection() {
        if (this.data.redirect_url && !this.isRedirecting) {
            this.performRedirection();
        }
    }
    
    performRedirection() {
        this.isRedirecting = true;
        
        // Show redirect notice
        const redirectNotice = document.getElementById('redirect-notice');
        redirectNotice.classList.remove('hidden');
        
        // Clear heartbeat
        if (this.heartbeatInterval) {
            clearInterval(this.heartbeatInterval);
        }
        
        // Notify Streamlit about redirect
        window.Streamlit.setComponentValue({
            type: 'redirect',
            user_id: this.data.user_id,
            redirect_url: this.data.redirect_url,
            timestamp: Date.now()
        });
        
        // Perform redirect after short delay
        setTimeout(() => {
            window.location.href = this.data.redirect_url;
        }, 2000);
    }
    
    cleanup() {
        if (this.heartbeatInterval) {
            clearInterval(this.heartbeatInterval);
        }
    }
}

// Initialize component when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    window.loadBalancerComponent = new LoadBalancerComponent();
});

// Cleanup on page unload
window.addEventListener('beforeunload', () => {
    if (window.loadBalancerComponent) {
        window.loadBalancerComponent.cleanup();
    }
});
